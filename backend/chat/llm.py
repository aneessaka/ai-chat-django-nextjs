"""Pluggable LLM providers.

Every provider exposes the same async generator interface, so swapping vendors
is a config change and the view never learns which one is in use. The mock
provider lets the whole app run, and the test suite pass, with no API key.
"""
from __future__ import annotations

import asyncio
import json
import os
from typing import AsyncIterator, Iterable

import httpx
from django.conf import settings


class LLMError(RuntimeError):
    pass


class LLMProvider:
    async def stream(self, messages: Iterable[dict], system: str) -> AsyncIterator[str]:
        raise NotImplementedError
        yield ""  # pragma: no cover

    async def title_for(self, first_message: str) -> str:
        words = first_message.strip().split()
        return " ".join(words[:8])[:120] or "New chat"


class MockProvider(LLMProvider):
    """Deterministic echo used for local dev, CI and the demo build."""

    async def stream(self, messages, system) -> AsyncIterator[str]:
        last = ""
        for m in messages:
            if m["role"] == "user":
                last = m["content"]
        reply = (
            f"You asked: **{last}**\n\n"
            "This is the mock provider, so the answer is canned — but everything "
            "around it is real: the tokens arrive one at a time over SSE, and the "
            "reply is written to the database as it streams.\n\n"
            "Markdown renders, including tables and code:\n\n"
            "```python\n"
            "async def stream(messages):\n"
            "    async for token in provider.stream(messages):\n"
            "        yield token\n"
            "```\n\n"
            "Set `LLM_PROVIDER=anthropic` or `openai` in `.env` to talk to a real "
            "model. Nothing else changes."
        )
        for token in reply.split(" "):
            await asyncio.sleep(0.03)
            yield token + " "


class OpenAIProvider(LLMProvider):
    def __init__(self):
        self.key = settings.OPENAI_API_KEY or os.getenv("OPENAI_API_KEY", "")
        if not self.key:
            raise LLMError("OPENAI_API_KEY is not set.")
        self.model = settings.LLM_MODEL or "gpt-4o-mini"

    async def stream(self, messages, system) -> AsyncIterator[str]:
        payload = {
            "model": self.model,
            "stream": True,
            "messages": [{"role": "system", "content": system}, *messages],
        }
        headers = {"Authorization": f"Bearer {self.key}"}
        async with httpx.AsyncClient(timeout=120) as client:
            async with client.stream(
                "POST",
                "https://api.openai.com/v1/chat/completions",
                json=payload,
                headers=headers,
            ) as resp:
                if resp.status_code >= 400:
                    body = await resp.aread()
                    raise LLMError(f"OpenAI returned {resp.status_code}: {body[:200]!r}")
                async for line in resp.aiter_lines():
                    if not line.startswith("data: "):
                        continue
                    chunk = line[6:]
                    if chunk.strip() == "[DONE]":
                        return
                    try:
                        delta = json.loads(chunk)["choices"][0]["delta"]
                    except (json.JSONDecodeError, KeyError, IndexError):
                        continue
                    if text := delta.get("content"):
                        yield text


class AnthropicProvider(LLMProvider):
    def __init__(self):
        self.key = settings.ANTHROPIC_API_KEY or os.getenv("ANTHROPIC_API_KEY", "")
        if not self.key:
            raise LLMError("ANTHROPIC_API_KEY is not set.")
        self.model = settings.LLM_MODEL or "claude-sonnet-4-6"

    async def stream(self, messages, system) -> AsyncIterator[str]:
        payload = {
            "model": self.model,
            "max_tokens": 2048,
            "stream": True,
            "system": system,
            "messages": list(messages),
        }
        headers = {
            "x-api-key": self.key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        async with httpx.AsyncClient(timeout=120) as client:
            async with client.stream(
                "POST",
                "https://api.anthropic.com/v1/messages",
                json=payload,
                headers=headers,
            ) as resp:
                if resp.status_code >= 400:
                    body = await resp.aread()
                    raise LLMError(
                        f"Anthropic returned {resp.status_code}: {body[:200]!r}"
                    )
                async for line in resp.aiter_lines():
                    if not line.startswith("data: "):
                        continue
                    try:
                        event = json.loads(line[6:])
                    except json.JSONDecodeError:
                        continue
                    if event.get("type") == "content_block_delta":
                        if text := event.get("delta", {}).get("text"):
                            yield text


_PROVIDERS = {
    "mock": MockProvider,
    "openai": OpenAIProvider,
    "anthropic": AnthropicProvider,
}


def get_provider(name: str | None = None) -> LLMProvider:
    name = (name or settings.LLM_PROVIDER or "mock").lower()
    try:
        return _PROVIDERS[name]()
    except KeyError:
        raise LLMError(
            f"Unknown LLM_PROVIDER {name!r}. Choose one of: {', '.join(_PROVIDERS)}."
        )
