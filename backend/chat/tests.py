import json

from django.contrib.auth import get_user_model
from django.test import AsyncClient, Client, TestCase
from django.urls import reverse

from .models import Conversation, Message

User = get_user_model()


class AuthTests(TestCase):
    def test_register_sets_httponly_cookies(self):
        resp = self.client.post(
            reverse("register"),
            data=json.dumps(
                {"username": "anees", "email": "a@b.co", "password": "s3cure-pass-99"}
            ),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 201)
        access = resp.cookies["access_token"]
        self.assertTrue(access["httponly"], "access token must not be readable by JS")
        self.assertIn("refresh_token", resp.cookies)

    def test_login_rejects_bad_password(self):
        User.objects.create_user("anees", password="s3cure-pass-99")
        resp = self.client.post(
            reverse("login"),
            data=json.dumps({"username": "anees", "password": "wrong"}),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 401)

    def test_me_requires_auth(self):
        self.assertEqual(self.client.get(reverse("me")).status_code, 401)


class AuthenticatedTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("anees", password="s3cure-pass-99")
        self.other = User.objects.create_user("someone", password="s3cure-pass-99")
        self.client = Client()
        self.client.post(
            reverse("login"),
            data=json.dumps({"username": "anees", "password": "s3cure-pass-99"}),
            content_type="application/json",
        )


class ConversationTests(AuthenticatedTestCase):
    def test_create_and_list(self):
        resp = self.client.post(
            "/api/conversations/",
            data=json.dumps({"title": "First chat"}),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 201)
        listed = self.client.get("/api/conversations/").json()
        self.assertEqual(len(listed), 1)

    def test_cannot_read_another_users_conversation(self):
        theirs = Conversation.objects.create(user=self.other, title="Private")
        resp = self.client.get(f"/api/conversations/{theirs.id}/")
        self.assertEqual(resp.status_code, 404)


class StreamTests(TestCase):
    """The streaming endpoint is a plain async view, so it needs the async client."""

    def setUp(self):
        self.user = User.objects.create_user("anees", password="s3cure-pass-99")
        self.other = User.objects.create_user("someone", password="s3cure-pass-99")

    async def _login(self, client=None):
        client = client or self.async_client
        await client.post(
            reverse("login"),
            data=json.dumps({"username": "anees", "password": "s3cure-pass-99"}),
            content_type="application/json",
        )
        return client

    async def _stream(self, conversation_id, content):
        client = await self._login()
        resp = await client.post(
            f"/api/conversations/{conversation_id}/stream/",
            data=json.dumps({"content": content}),
            content_type="application/json",
        )
        body = ""
        if getattr(resp, "streaming", False):
            async for chunk in resp.streaming_content:
                body += chunk.decode() if isinstance(chunk, bytes) else chunk
        return resp, body

    async def test_stream_emits_tokens_and_persists_both_messages(self):
        convo = await Conversation.objects.acreate(user=self.user)
        resp, body = await self._stream(convo.id, "Hello there")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "text/event-stream")
        self.assertEqual(resp["X-Accel-Buffering"], "no")
        self.assertIn("event: token", body)
        self.assertIn("event: done", body)

        stored = [m async for m in convo.messages.all()]
        self.assertEqual([m.role for m in stored], ["user", "assistant"])
        self.assertEqual(stored[0].content, "Hello there")
        self.assertIn("Hello there", stored[1].content)
        self.assertFalse(stored[1].truncated)

    async def test_title_is_generated_from_the_first_message(self):
        convo = await Conversation.objects.acreate(user=self.user)
        await self._stream(convo.id, "How do I deploy a Django app to Railway")
        await convo.arefresh_from_db()
        self.assertTrue(convo.title.startswith("How do I deploy"))

    async def test_abandoned_stream_still_saves_the_partial_reply(self):
        """Client disconnects mid-stream: whatever arrived must survive."""
        convo = await Conversation.objects.acreate(user=self.user)
        client = await self._login()
        resp = await client.post(
            f"/api/conversations/{convo.id}/stream/",
            data=json.dumps({"content": "Hello"}),
            content_type="application/json",
        )
        iterator = resp.streaming_content.__aiter__()
        await iterator.__anext__()  # start event
        await iterator.__anext__()  # first token
        await iterator.aclose()  # the browser goes away

        assistant = await convo.messages.filter(role="assistant").afirst()
        self.assertIsNotNone(assistant, "partial reply was dropped on disconnect")
        self.assertTrue(assistant.truncated)
        self.assertTrue(assistant.content)

    async def test_empty_message_is_rejected(self):
        convo = await Conversation.objects.acreate(user=self.user)
        resp, _ = await self._stream(convo.id, "   ")
        self.assertEqual(resp.status_code, 400)

    async def test_stream_requires_auth(self):
        convo = await Conversation.objects.acreate(user=self.user)
        resp = await AsyncClient().post(
            f"/api/conversations/{convo.id}/stream/",
            data=json.dumps({"content": "hi"}),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 401)

    async def test_cannot_stream_into_another_users_conversation(self):
        theirs = await Conversation.objects.acreate(user=self.other)
        resp, _ = await self._stream(theirs.id, "hi")
        self.assertEqual(resp.status_code, 404)


class ContextWindowTests(TestCase):
    def test_old_turns_are_replaced_by_the_summary(self):
        from django.test import override_settings

        from .context import build_messages

        user = User.objects.create_user("anees", password="s3cure-pass-99")
        convo = Conversation.objects.create(user=user, summary="They discussed Django.")
        history = [
            Message(conversation=convo, role="user", content=f"msg {i}")
            for i in range(50)
        ]
        with override_settings(CONTEXT_MESSAGE_LIMIT=5):
            payload = build_messages(convo, history)
        self.assertEqual(len(payload), 6)  # 5 recent + 1 summary
        self.assertIn("They discussed Django", payload[0]["content"])
        self.assertEqual(payload[-1]["content"], "msg 49")
