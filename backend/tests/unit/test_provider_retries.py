"""Bounded retry policy of the AI provider client (001 T069, brief §9).

Retries happen only for HTTP 429, HTTP 5xx and timeouts. Other 4xx errors are
never retried. Sleeping is patched, so these tests never wait.
"""

from __future__ import annotations

import httpx
import pytest
from app.modules.tutor import provider as provider_module
from app.modules.tutor.provider import OpenAICompatibleProvider

OK_BODY = {"choices": [{"message": {"content": "مرحبا"}}]}


def _provider(handler, *, max_retries: int = 2) -> OpenAICompatibleProvider:
    return OpenAICompatibleProvider(
        name="test",
        base_url="https://provider.invalid/v1",
        api_key="test-key",
        model="test-model",
        timeout=5,
        max_retries=max_retries,
        retry_backoff_seconds=0.5,
        transport=httpx.MockTransport(handler),
    )


def _sequence(*steps):
    """Build a handler that plays back responses/exceptions in order and counts calls."""
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        step = steps[min(len(calls), len(steps) - 1)]
        calls.append(1)
        if isinstance(step, Exception):
            raise step
        status, headers = step if isinstance(step, tuple) else (step, {})
        body = OK_BODY if status == 200 else {"error": "x"}
        return httpx.Response(status, json=body, headers=headers)

    return handler, calls


@pytest.fixture
def sleeps(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    recorded: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        recorded.append(seconds)

    monkeypatch.setattr(provider_module.asyncio, "sleep", fake_sleep)
    return recorded


@pytest.mark.asyncio
async def test_429_then_success_retries_once(sleeps: list[float]) -> None:
    handler, calls = _sequence(429, 200)
    assert await _provider(handler)._chat([]) == "مرحبا"
    assert len(calls) == 2
    assert sleeps == [0.5]


@pytest.mark.asyncio
async def test_429_honours_retry_after_but_is_capped(sleeps: list[float]) -> None:
    handler, _ = _sequence((429, {"Retry-After": "3"}), (429, {"Retry-After": "120"}), 200)
    assert await _provider(handler)._chat([]) == "مرحبا"
    assert sleeps == [3.0, provider_module.MAX_BACKOFF_SECONDS]


@pytest.mark.asyncio
async def test_5xx_twice_then_success(sleeps: list[float]) -> None:
    handler, calls = _sequence(503, 500, 200)
    assert await _provider(handler)._chat([]) == "مرحبا"
    assert len(calls) == 3
    assert sleeps == [0.5, 1.0]  # exponential backoff


@pytest.mark.asyncio
async def test_timeout_then_success(sleeps: list[float]) -> None:
    handler, calls = _sequence(httpx.ReadTimeout("slow"), 200)
    assert await _provider(handler)._chat([]) == "مرحبا"
    assert len(calls) == 2


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [400, 401, 403, 404, 422])
async def test_other_4xx_is_never_retried(status: int, sleeps: list[float]) -> None:
    handler, calls = _sequence(status, 200)
    with pytest.raises(httpx.HTTPStatusError):
        await _provider(handler)._chat([])
    assert len(calls) == 1
    assert sleeps == []


@pytest.mark.asyncio
async def test_retries_are_bounded_then_error_surfaces(sleeps: list[float]) -> None:
    handler, calls = _sequence(503)
    with pytest.raises(httpx.HTTPStatusError):
        await _provider(handler, max_retries=2)._chat([])
    assert len(calls) == 3  # 1 attempt + 2 retries
    assert len(sleeps) == 2


@pytest.mark.asyncio
async def test_zero_retries_disables_retrying(sleeps: list[float]) -> None:
    handler, calls = _sequence(503, 200)
    with pytest.raises(httpx.HTTPStatusError):
        await _provider(handler, max_retries=0)._chat([])
    assert len(calls) == 1


@pytest.mark.asyncio
async def test_non_transient_network_error_is_not_retried(sleeps: list[float]) -> None:
    handler, calls = _sequence(httpx.ConnectError("refused"), 200)
    with pytest.raises(httpx.ConnectError):
        await _provider(handler)._chat([])
    assert len(calls) == 1
