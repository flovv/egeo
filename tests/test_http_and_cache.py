"""Unit tests for HttpLLMClient (with httpx.MockTransport), retries, SQLite cache, and budget cap."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from egeo.integrations.cache import BudgetExceededError, CostTracker, ResponseCache
from egeo.integrations.llm import HttpLLMClient, extract_json_object


def test_response_cache_roundtrip(tmp_path: Path) -> None:
    cache = ResponseCache(tmp_path / "cache.db")
    key = cache.make_key("openai/gpt-5", "sys", "usr", 0.0, True)
    assert cache.get(key) is None

    cache.set(key, "openai/gpt-5", '{"ok": true}', prompt_tokens=10, completion_tokens=5, cost_usd=0.001)
    hit = cache.get(key)
    assert hit is not None
    assert hit["content"] == '{"ok": true}'
    assert hit["prompt_tokens"] == 10
    assert hit["completion_tokens"] == 5
    cache.close()


def test_cost_tracker_enforces_budget_cap() -> None:
    tracker = CostTracker(max_cost_usd=0.05)
    tracker.check_budget()
    tracker.record(1000, 500, 0.06, cached=False)
    with pytest.raises(BudgetExceededError):
        tracker.check_budget()


def test_extract_json_object_handles_fences_and_prose() -> None:
    fenced = '```json\n{"ranking": ["a", "b"]}\n```'
    assert extract_json_object(fenced) == {"ranking": ["a", "b"]}
    noisy = 'Here is the result: {"passed": true} thanks!'
    assert extract_json_object(noisy) == {"passed": True}


@pytest.mark.asyncio
async def test_http_client_openrouter_retry_and_cache_hit(tmp_path: Path) -> None:
    attempts = {"count": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        attempts["count"] += 1
        assert request.url == httpx.URL("https://openrouter.ai/api/v1/chat/completions")
        assert request.headers["authorization"] == "Bearer test-or-key"
        # Fail first call with 429, succeed on retry
        if attempts["count"] == 1:
            return httpx.Response(429, headers={"Retry-After": "0"}, json={"error": "rate_limited"})
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": '{"ranking": ["p1", "p2"]}'}}],
                "usage": {"prompt_tokens": 120, "completion_tokens": 30, "cost": 0.002},
            },
        )

    client = HttpLLMClient(
        provider="openrouter",
        api_key="test-or-key",
        cache_path=str(tmp_path / "or_cache.db"),
        max_retries=2,
        base_backoff_seconds=0.0,
        transport=httpx.MockTransport(handler),
    )
    try:
        r1 = await client.complete(
            model="openai/gpt-5",
            system_prompt="sys",
            user_prompt="usr",
            temperature=0.0,
            json_mode=True,
        )
        assert r1.cached is False
        assert attempts["count"] == 2
        assert json.loads(r1.content)["ranking"] == ["p1", "p2"]
        assert client.cost_tracker.api_calls == 1
        assert client.cost_tracker.total_cost_usd == pytest.approx(0.002)

        # Second identical call hits SQLite cache — zero additional HTTP requests
        r2 = await client.complete(
            model="openai/gpt-5",
            system_prompt="sys",
            user_prompt="usr",
            temperature=0.0,
            json_mode=True,
        )
        assert r2.cached is True
        assert attempts["count"] == 2
        assert client.cost_tracker.cache_hits == 1
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_http_client_anthropic_and_ollama_routing(tmp_path: Path) -> None:
    seen_urls: list[str] = []

    def anthropic_handler(request: httpx.Request) -> httpx.Response:
        seen_urls.append(str(request.url))
        assert request.headers["x-api-key"] == "test-ant-key"
        body = json.loads(request.content.decode("utf-8"))
        assert body["model"] == "claude-sonnet-4.5"
        return httpx.Response(
            200,
            json={
                "content": [{"type": "text", "text": '{"ok": "claude"}'}],
                "usage": {"input_tokens": 50, "output_tokens": 20},
            },
        )

    ant = HttpLLMClient(
        provider="anthropic",
        api_key="test-ant-key",
        cache_path=None,
        transport=httpx.MockTransport(anthropic_handler),
    )
    try:
        res = await ant.complete(
            model="anthropic/claude-sonnet-4.5",
            system_prompt="sys",
            user_prompt="usr",
        )
        assert json.loads(res.content) == {"ok": "claude"}
        assert seen_urls[-1] == "https://api.anthropic.com/v1/messages"
    finally:
        await ant.aclose()

    def ollama_handler(request: httpx.Request) -> httpx.Response:
        seen_urls.append(str(request.url))
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": '{"ok": "ollama"}'}}],
                "usage": {"prompt_tokens": 40, "completion_tokens": 10},
            },
        )

    oll = HttpLLMClient(
        provider="ollama",
        base_url="http://localhost:11434/v1",
        cache_path=None,
        transport=httpx.MockTransport(ollama_handler),
    )
    try:
        res = await oll.complete(model="llama4:latest", system_prompt="sys", user_prompt="usr")
        assert json.loads(res.content) == {"ok": "ollama"}
        assert seen_urls[-1] == "http://localhost:11434/v1/chat/completions"
    finally:
        await oll.aclose()
