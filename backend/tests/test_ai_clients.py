"""AI SDK compatibility: calls go through a mock HTTP transport, no network or real keys."""
import asyncio
import json

import httpx2 as httpx
import anthropic
from openai import AsyncOpenAI

from app.services.ai_suggestion_service import AISuggestionService


def _svc():
    svc = AISuggestionService()

    def handler(request: httpx.Request) -> httpx.Response:
        if "anthropic" in request.url.host:
            return httpx.Response(200, json={"id": "m", "type": "message", "role": "assistant", "model": "x",
                                             "content": [{"type": "text", "text": " suggestion-a "}],
                                             "stop_reason": "end_turn", "usage": {"input_tokens": 1, "output_tokens": 1}})
        return httpx.Response(200, json={"id": "c", "object": "chat.completion", "created": 1, "model": "x",
                                         "choices": [{"index": 0, "finish_reason": "stop",
                                                      "message": {"role": "assistant", "content": " suggestion-o "}}]})

    transport = httpx.MockTransport(handler)
    svc.openai_client = AsyncOpenAI(api_key="test-key", http_client=httpx.AsyncClient(transport=transport))
    svc.anthropic_client = anthropic.AsyncAnthropic(api_key="test-key", http_client=httpx.AsyncClient(transport=transport))

    async def no_alts(*a, **k):
        return []
    svc._get_alternatives = no_alts
    return svc


def test_openai_suggestion_with_current_sdk():
    r = asyncio.run(_svc()._get_openai_suggestion("p", "text"))
    assert r["suggestion"] == "suggestion-o"


def test_anthropic_suggestion_with_current_sdk():
    r = asyncio.run(_svc()._get_anthropic_suggestion("p", "text"))
    assert r["suggestion"] == "suggestion-a"
