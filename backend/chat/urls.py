from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("conversations", views.ConversationViewSet, basename="conversation")

urlpatterns = [
    path("auth/register/", views.register, name="register"),
    path("auth/login/", views.login, name="login"),
    path("auth/refresh/", views.refresh_token, name="refresh"),
    path("auth/logout/", views.logout, name="logout"),
    path("auth/me/", views.me, name="me"),
    path(
        "conversations/<int:conversation_id>/messages/",
        views.messages,
        name="conversation-messages",
    ),
    path(
        "conversations/<int:conversation_id>/stream/",
        views.stream_message,
        name="conversation-stream",
    ),
    path("", include(router.urls)),
]
