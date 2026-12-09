"""Tutor provider abstraction (R-4 stays open until Omar approves a model)."""

from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass
from typing import Literal, Protocol

import httpx

from app.core.settings import Settings

Grounding = Literal["sourced", "generated", "declined_redirect", "fictional_labelled"]


@dataclass
class TutorReply:
    text: str
    grounding: Grounding


class TutorProvider(Protocol):
    name: str

    async def reply(
        self,
        *,
        system_prompt: str,
        messages: list[dict],
        lesson_content: str,
        lesson_title: str,
        question: str,
    ) -> TutorReply: ...

    async def summarize(
        self, *, existing_summary: str | None, transcript_slice: list[dict], lesson_title: str
    ) -> str: ...


_JSON_OBJECT = re.compile(r"\{.*\}", re.DOTALL)

MAX_BACKOFF_SECONDS = 8.0


def _is_retryable(exc: Exception) -> bool:
    """Only transient failures are retried: HTTP 429, HTTP 5xx, and timeouts."""
    if isinstance(exc, httpx.TimeoutException):
        return True
    if isinstance(exc, httpx.HTTPStatusError):
        status = exc.response.status_code
        return status == 429 or 500 <= status <= 599
    return False


def _retry_delay(exc: Exception, attempt: int, base: float) -> float:
    """Exponential backoff, honouring a numeric Retry-After on 429; always capped."""
    delay = base * (2**attempt)
    if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code == 429:
        retry_after = exc.response.headers.get("Retry-After", "")
        try:
            delay = max(delay, float(retry_after))
        except ValueError:
            pass
    return min(delay, MAX_BACKOFF_SECONDS)


_LABELS = {"sourced", "generated", "declined_redirect", "fictional_labelled"}
_LOOSE_GROUNDING = re.compile(r'"grounding"\s*:\s*"([a-z_]+)"')
_LOOSE_ANSWER = re.compile(r'"answer"\s*:\s*"?(.*)', re.DOTALL)
_UNICODE_ESCAPE = re.compile(r"\\u([0-9a-fA-F]{4})")
_BROKEN_ESCAPE = re.compile(r"\\u[0-9a-fA-F]{0,3}|\\(?=[^nrt\"\\])")
_MARKDOWN_EMPHASIS = re.compile(r"(\*\*|__)(.+?)\1", re.DOTALL)
_MARKDOWN_HEADING = re.compile(r"^\s{0,3}#{1,6}\s+", re.MULTILINE)


def _clean_text(text: str) -> str:
    """The UI shows plain text: drop Markdown emphasis and heading marks."""
    text = _MARKDOWN_EMPHASIS.sub(r"\2", text)
    return _MARKDOWN_HEADING.sub("", text).strip()


def _loose_reply(text: str) -> TutorReply | None:
    """Recover `{grounding, answer}` from almost-JSON (bad escapes, missing quotes).

    Seen in the V1.3 benchmark: some models emit `"answer": "\\u06\\u0647..."` or an
    unquoted answer. Without this the student saw the raw JSON text.
    """
    answer_match = _LOOSE_ANSWER.search(text)
    if not answer_match:
        return None
    answer = answer_match.group(1).strip()
    answer = re.sub(r'"?\s*}?\s*(```)?\s*$', "", answer)
    answer = _UNICODE_ESCAPE.sub(lambda m: chr(int(m.group(1), 16)), answer)
    answer = _BROKEN_ESCAPE.sub("", answer)
    answer = answer.replace("\\n", "\n").replace('\\"', '"').replace("\\\\", "\\")
    answer = _clean_text(answer)
    if not answer:
        return None
    grounding_match = _LOOSE_GROUNDING.search(text)
    grounding = grounding_match.group(1) if grounding_match else "generated"
    if grounding not in _LABELS:
        grounding = "generated"
    return TutorReply(text=answer, grounding=grounding)  # type: ignore[arg-type]


def _parse_reply(raw: str) -> TutorReply:
    text = raw.strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text[text.find("{") :] if "{" in text else text
    match = _JSON_OBJECT.search(text)
    if match:
        try:
            payload = json.loads(match.group(0))
            grounding = payload.get("grounding", "generated")
            answer = _clean_text(str(payload.get("answer", "")))
            if answer:
                if grounding not in _LABELS:
                    grounding = "generated"
                return TutorReply(text=answer, grounding=grounding)
        except json.JSONDecodeError:
            pass
    loose = _loose_reply(text)
    if loose is not None:
        return loose
    return TutorReply(text=_clean_text(raw), grounding="generated")


class OpenAICompatibleProvider:
    """Works for OpenAI, Groq, and any OpenAI-compatible endpoint."""

    def __init__(
        self,
        *,
        name: str,
        base_url: str,
        api_key: str,
        model: str,
        timeout: float,
        max_retries: int = 2,
        retry_backoff_seconds: float = 0.5,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.name = name
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self.max_retries = max_retries
        self.retry_backoff_seconds = retry_backoff_seconds
        self._transport = transport

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}

    async def _chat(self, messages: list[dict], *, temperature: float = 0.2) -> str:
        payload = {"model": self.model, "messages": messages, "temperature": temperature}
        attempt = 0
        async with httpx.AsyncClient(timeout=self.timeout, transport=self._transport) as client:
            while True:
                try:
                    response = await client.post(
                        f"{self.base_url}/chat/completions", headers=self._headers(), json=payload
                    )
                    response.raise_for_status()
                    data = response.json()
                    return str(data["choices"][0]["message"]["content"])
                except (httpx.TimeoutException, httpx.HTTPStatusError) as exc:
                    if attempt >= self.max_retries or not _is_retryable(exc):
                        raise
                    await asyncio.sleep(
                        _retry_delay(exc, attempt, self.retry_backoff_seconds)
                    )
                    attempt += 1

    async def reply(
        self,
        *,
        system_prompt: str,
        messages: list[dict],
        lesson_content: str,
        lesson_title: str,
        question: str,
    ) -> TutorReply:
        chat_messages = [{"role": "system", "content": system_prompt}, *messages]
        raw = await self._chat(chat_messages)
        return _parse_reply(raw)

    async def summarize(
        self, *, existing_summary: str | None, transcript_slice: list[dict], lesson_title: str
    ) -> str:
        transcript = "\n".join(
            f"{'الطالب' if m['role'] == 'student' else 'المعلم'}: {m['content']}"
            for m in transcript_slice
        )
        instruction = (
            "اكتب ملخصًا عربيًا جديدًا يدمج «الملخص السابق» مع «المحادثة الجديدة»، "
            "لأن المعلم لن يرى بعد ذلك إلا هذا الملخص. احتفظ بكل التفاصيل المفيدة "
            "في نقاط قصيرة:\n"
            "- الموضوعات التي سأل عنها الطالب وما شرحه المعلم وبأي أسلوب (مثل التبسيط).\n"
            "- كل سؤال مراجعة طرحه المعلم، وإجابة الطالب عنه، وهل كانت صحيحة.\n"
            "- ما فهمه الطالب جيدًا، وما التبس عليه أو أخطأ فيه.\n"
            "- آخر شيء عرضه المعلم أو طلبه ولم يكتمل بعد.\n"
            "لا تضف معلومات من خارج المحادثة، ولا تحذف تفصيلًا من الملخص السابق ما زال مهمًا.\n"
            f"الدرس: {lesson_title}\n"
            f"الملخص السابق: {existing_summary or 'لا يوجد'}\n"
            f"المحادثة الجديدة:\n{transcript}"
        )
        raw = await self._chat([{"role": "user", "content": instruction}], temperature=0.1)
        return raw.strip()


def build_provider(settings: Settings) -> TutorProvider:
    if settings.ai_provider == "mock":
        from app.modules.tutor.mock import MockGroundedProvider

        return MockGroundedProvider()

    base_url = {
        "openai": "https://api.openai.com/v1",
        "groq": "https://api.groq.com/openai/v1",
        "custom": settings.ai_base_url,
    }[settings.ai_provider]

    if not base_url:
        raise RuntimeError("AI_BASE_URL is required when AI_PROVIDER=custom")
    if not settings.ai_api_key:
        raise RuntimeError(
            f"AI_API_KEY is required when AI_PROVIDER={settings.ai_provider}"
        )

    return OpenAICompatibleProvider(
        name=settings.ai_provider,
        base_url=base_url,
        api_key=settings.ai_api_key,
        model=settings.ai_model,
        timeout=settings.ai_timeout_seconds,
        max_retries=settings.ai_max_retries,
        retry_backoff_seconds=settings.ai_retry_backoff_seconds,
    )
