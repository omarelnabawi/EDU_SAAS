"""Tutor provider abstraction (R-4 stays open until Omar approves a model)."""

from __future__ import annotations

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
            answer = str(payload.get("answer", "")).strip()
            if answer:
                if grounding not in {
                    "sourced",
                    "generated",
                    "declined_redirect",
                    "fictional_labelled",
                }:
                    grounding = "generated"
                return TutorReply(text=answer, grounding=grounding)
        except json.JSONDecodeError:
            pass
    return TutorReply(text=raw.strip(), grounding="generated")


class OpenAICompatibleProvider:
    """Works for OpenAI, Groq, and any OpenAI-compatible endpoint."""

    def __init__(
        self, *, name: str, base_url: str, api_key: str, model: str, timeout: float
    ) -> None:
        self.name = name
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}

    async def _chat(self, messages: list[dict], *, temperature: float = 0.2) -> str:
        payload = {"model": self.model, "messages": messages, "temperature": temperature}
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.base_url}/chat/completions", headers=self._headers(), json=payload
            )
            response.raise_for_status()
            data = response.json()
        return str(data["choices"][0]["message"]["content"])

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
            "لخّص المحادثة التالية في ٣ أسطر عربية كحد أقصى، مع الحفاظ على ما فهمه الطالب "
            "وما التبس عليه. لا تضف معلومات جديدة.\n"
            f"الدرس: {lesson_title}\n"
            f"الملخص السابق: {existing_summary or 'لا يوجد'}\n"
            f"المحادثة:\n{transcript}"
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
    )
