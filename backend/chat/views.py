import json

from asgiref.sync import sync_to_async
from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.http import StreamingHttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from rest_framework import status, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from .auth import clear_auth_cookies, set_auth_cookies, user_id_from_cookie
from .context import build_messages
from .llm import LLMError, get_provider
from .models import Conversation, Message
from .serializers import (
    ConversationDetailSerializer,
    ConversationSerializer,
    MessageSerializer,
    RegisterSerializer,
    UserSerializer,
)

User = get_user_model()


# --- auth --------------------------------------------------------------------

@api_view(["POST"])
@permission_classes([AllowAny])
def register(request):
    serializer = RegisterSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    user = serializer.save()
    refresh = RefreshToken.for_user(user)
    response = Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)
    return set_auth_cookies(response, refresh.access_token, refresh)


@api_view(["POST"])
@permission_classes([AllowAny])
def login(request):
    user = authenticate(
        username=request.data.get("username"), password=request.data.get("password")
    )
    if user is None:
        return Response(
            {"detail": "That username and password don't match an account."},
            status=status.HTTP_401_UNAUTHORIZED,
        )
    refresh = RefreshToken.for_user(user)
    response = Response(UserSerializer(user).data)
    return set_auth_cookies(response, refresh.access_token, refresh)


@api_view(["POST"])
@permission_classes([AllowAny])
def refresh_token(request):
    raw = request.COOKIES.get(settings.REFRESH_COOKIE)
    if not raw:
        return Response({"detail": "No refresh token."}, status=401)
    try:
        refresh = RefreshToken(raw)
    except TokenError:
        return clear_auth_cookies(Response({"detail": "Session expired."}, status=401))
    response = Response({"detail": "Refreshed."})
    if settings.SIMPLE_JWT.get("ROTATE_REFRESH_TOKENS"):
        user = User.objects.filter(pk=refresh["user_id"]).first()
        if user is None:
            return clear_auth_cookies(Response({"detail": "Session expired."}, status=401))
        rotated = RefreshToken.for_user(user)
        return set_auth_cookies(response, rotated.access_token, rotated)
    return set_auth_cookies(response, refresh.access_token)


@api_view(["POST"])
@permission_classes([AllowAny])
def logout(request):
    return clear_auth_cookies(Response({"detail": "Signed out."}))


@api_view(["GET"])
def me(request):
    return Response(UserSerializer(request.user).data)


# --- conversations -----------------------------------------------------------

class ConversationViewSet(viewsets.ModelViewSet):
    serializer_class = ConversationSerializer

    def get_queryset(self):
        return Conversation.objects.filter(user=self.request.user)

    def get_serializer_class(self):
        if self.action == "retrieve":
            return ConversationDetailSerializer
        return ConversationSerializer

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


@api_view(["GET"])
def messages(request, conversation_id):
    conversation = Conversation.objects.filter(
        pk=conversation_id, user=request.user
    ).first()
    if conversation is None:
        return Response({"detail": "Conversation not found."}, status=404)
    return Response(MessageSerializer(conversation.messages.all(), many=True).data)


# --- streaming ---------------------------------------------------------------

def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


@sync_to_async
def _load(conversation_id, user_id):
    conversation = Conversation.objects.filter(
        pk=conversation_id, user_id=user_id
    ).first()
    if conversation is None:
        return None, []
    return conversation, list(conversation.messages.all())


async def self_clean(assistant_message, collected):
    """Keep a partial reply, drop an empty placeholder."""
    if collected:
        assistant_message.content = "".join(collected)
        assistant_message.truncated = True
        await assistant_message.asave(update_fields=["content", "truncated"])
    else:
        await assistant_message.adelete()


@csrf_exempt
async def stream_message(request, conversation_id):
    """POST a user message, get the assistant reply back token by token."""
    if request.method != "POST":
        return JsonResponse({"detail": "Use POST."}, status=405)

    user_id = user_id_from_cookie(request)
    if user_id is None:
        return JsonResponse({"detail": "Sign in to continue."}, status=401)

    try:
        content = json.loads(request.body or b"{}").get("content", "").strip()
    except json.JSONDecodeError:
        return JsonResponse({"detail": "Send a JSON body."}, status=400)
    if not content:
        return JsonResponse({"detail": "Message can't be empty."}, status=400)

    conversation, history = await _load(conversation_id, user_id)
    if conversation is None:
        return JsonResponse({"detail": "Conversation not found."}, status=404)

    user_message = await Message.objects.acreate(
        conversation=conversation, role=Message.Role.USER, content=content
    )
    history.append(user_message)

    if not conversation.title:
        conversation.title = " ".join(content.split()[:8])[:120]
        await conversation.asave(update_fields=["title", "updated_at"])

    # The assistant row is created up front and flushed as tokens arrive.
    # Doing the write in the generator's finally block looks tidier but does not
    # survive a client disconnect: closing an async generator raises
    # GeneratorExit, and awaiting after that point is not allowed, so the reply
    # would be lost exactly when it matters most.
    assistant_message = await Message.objects.acreate(
        conversation=conversation,
        role=Message.Role.ASSISTANT,
        content="",
        truncated=True,
    )
    await conversation.asave(update_fields=["updated_at"])

    FLUSH_EVERY = 12

    async def body():
        collected: list[str] = []

        async def flush(done: bool = False):
            assistant_message.content = "".join(collected)
            assistant_message.truncated = not done
            await assistant_message.asave(update_fields=["content", "truncated"])

        yield _sse(
            "start",
            {
                "message_id": user_message.id,
                "assistant_message_id": assistant_message.id,
                "title": conversation.title,
            },
        )
        try:
            provider = get_provider()
            prompt = build_messages(conversation, history)
            async for token in provider.stream(prompt, settings.LLM_SYSTEM_PROMPT):
                collected.append(token)
                count = len(collected)
                # Persist before yielding, so anything the client has seen is
                # already durable if the connection drops on the next chunk.
                if count == 1 or count % FLUSH_EVERY == 0:
                    await flush()
                yield _sse("token", {"text": token})
            await flush(done=True)
            yield _sse("done", {"assistant_message_id": assistant_message.id})
        except LLMError as exc:
            await self_clean(assistant_message, collected)
            yield _sse("error", {"detail": str(exc)})
        except Exception:  # noqa: BLE001 - clean message out, details to the log
            await self_clean(assistant_message, collected)
            yield _sse("error", {"detail": "The model request failed. Try again."})

    response = StreamingHttpResponse(body(), content_type="text/event-stream")
    response["Cache-Control"] = "no-cache"
    response["X-Accel-Buffering"] = "no"  # keeps nginx from swallowing the stream
    return response
