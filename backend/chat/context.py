"""Builds the prompt sent to the model.

Replaying an entire conversation on every turn is what makes a chat app get
slower and more expensive the longer it runs. Instead the last N turns go
through verbatim and anything older is represented by the stored summary.
"""
from django.conf import settings

from .models import Message


def build_messages(conversation, history: list[Message]) -> list[dict]:
    recent = history[-settings.CONTEXT_MESSAGE_LIMIT :]
    payload = [{"role": m.role, "content": m.content} for m in recent if m.content]
    if conversation.summary and len(history) > len(recent):
        payload.insert(
            0,
            {
                "role": "user",
                "content": (
                    "Summary of the earlier part of this conversation:\n"
                    f"{conversation.summary}"
                ),
            },
        )
    return payload


def needs_summary(history_count: int) -> bool:
    return history_count >= settings.SUMMARY_TRIGGER
