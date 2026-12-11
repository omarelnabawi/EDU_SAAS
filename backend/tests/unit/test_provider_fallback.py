"""V2.1: Groq first, Gemini when Groq fails; vendor keys from .env."""

from __future__ import annotations

import httpx
import pytest
from app.core.settings import Settings
from app.modules.tutor.provider import (
    FallbackProvider,
    OpenAICompatibleProvider,
    TutorReply,
    build_provider,
)

REPLY = '{"answer": "الإجابة", "grounding": "sourced"}'


def _remote(name: str, handler, *, max_retries: int = 0) -> OpenAICompatibleProvider:
    return OpenAICompatibleProvider(
        name=name,
        base_url="https://provider.invalid/v1",
        api_key="k",
        model="m",
        timeout=5,
        max_retries=max_retries,
        transport=httpx.MockTransport(handler),
    )


def _counting(status: int, content: str = REPLY):
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        if status != 200:
            return httpx.Response(status, json={"error": "x"})
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    return handler, calls


ARGS = dict(system_prompt="s", messages=[], lesson_content="c", lesson_title="t", question="q")


@pytest.mark.asyncio
async def test_primary_ok_fallback_not_called() -> None:
    ok, ok_calls = _counting(200)
    spare, spare_calls = _counting(200)
    provider = FallbackProvider(_remote("groq", ok), _remote("gemini", spare))
    reply = await provider.reply(**ARGS)
    assert reply == TutorReply(text="الإجابة", grounding="sourced")
    assert (len(ok_calls), len(spare_calls)) == (1, 0)


@pytest.mark.parametrize("status", [429, 500, 401])
@pytest.mark.asyncio
async def test_primary_failure_uses_fallback_once(status: int) -> None:
    bad, bad_calls = _counting(status)
    spare, spare_calls = _counting(200)
    provider = FallbackProvider(_remote("groq", bad), _remote("gemini", spare))
    assert (await provider.reply(**ARGS)).text == "الإجابة"
    assert (len(bad_calls), len(spare_calls)) == (1, 1)


@pytest.mark.asyncio
async def test_both_fail_raises() -> None:
    bad, _ = _counting(429)
    worse, _ = _counting(503)
    provider = FallbackProvider(_remote("groq", bad), _remote("gemini", worse))
    with pytest.raises(httpx.HTTPStatusError):
        await provider.reply(**ARGS)


@pytest.mark.asyncio
async def test_summary_also_falls_back() -> None:
    bad, _ = _counting(429)
    spare, _ = _counting(200, "ملخص")
    provider = FallbackProvider(_remote("groq", bad), _remote("gemini", spare))
    summary = await provider.summarize(existing_summary=None, transcript_slice=[], lesson_title="t")
    assert summary == "ملخص"


def test_build_uses_vendor_keys_and_no_primary_retries() -> None:
    settings = Settings(
        _env_file=None,
        ai_provider="groq",
        ai_model="openai/gpt-oss-120b",
        ai_fallback_provider="gemini",
        ai_fallback_model="gemini-3.5-flash-lite",
        groq_api_key="g-key",
        gemini_api_key="m-key",
    )
    provider = build_provider(settings)
    assert isinstance(provider, FallbackProvider)
    assert provider.primary.api_key == "g-key" and provider.primary.max_retries == 0
    assert provider.fallback.api_key == "m-key"
    assert provider.fallback.base_url.startswith("https://generativelanguage.googleapis.com")
    assert provider.fallback.max_retries == settings.ai_max_retries


def test_build_without_fallback_keeps_retries() -> None:
    settings = Settings(
        _env_file=None, ai_provider="groq", ai_model="x", groq_api_key="g", ai_max_retries=2
    )
    provider = build_provider(settings)
    assert isinstance(provider, OpenAICompatibleProvider) and provider.max_retries == 2


def test_missing_fallback_key_is_refused() -> None:
    settings = Settings(
        _env_file=None,
        ai_provider="groq",
        ai_model="x",
        groq_api_key="g",
        ai_fallback_provider="gemini",
        ai_fallback_model="y",
    )
    with pytest.raises(RuntimeError, match="AI_FALLBACK_API_KEY"):
        build_provider(settings)
