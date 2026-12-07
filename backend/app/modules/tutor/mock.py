"""Deterministic, offline grounding provider used for demo and tests.

It is NOT an AI model. It performs extractive selection from the approved
lesson text so the demo can run with zero external credentials while R-4
(provider/model selection) remains an open governance decision.
"""

from __future__ import annotations

import re

from app.modules.tutor.provider import TutorReply

_TASHKEEL = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED]")
_SENTENCE_SPLIT = re.compile(r"(?<=[.!؟])\s+|\n+")
_TOKEN = re.compile(r"[\w\u0600-\u06FF]+")

_STOPWORDS = {
    "من", "في", "على", "عن", "الى", "إلى", "مع", "هذا", "هذه", "ذلك", "تلك",
    "التي", "الذي", "الذين", "ما", "ماذا", "متى", "أين", "كيف", "لماذا", "هل",
    "كان", "كانت", "يكون", "هو", "هي", "هم", "أن", "ان", "إن", "قد", "لقد",
    "ثم", "أو", "او", "و", "لا", "لم", "لن", "كل", "بعض", "بعد", "قبل", "بين",
    "درس", "الدرس", "اشرح", "وضح", "اذكر", "قل", "لي", "عني", "اي",
    "أي", "ايضا", "أيضًا", "كذلك", "حيث", "عند", "عندما", "لكن", "حتى",
}

_MIN_TOKEN_LEN = 3
_MAX_SUMMARY_CHARS = 600


def normalize(text: str) -> str:
    text = _TASHKEEL.sub("", text)
    text = re.sub(r"[أإآٱ]", "ا", text)
    text = text.replace("ى", "ي").replace("ة", "ه")
    return text


def tokens(text: str) -> set[str]:
    return {
        token
        for token in _TOKEN.findall(normalize(text).lower())
        if len(token) >= _MIN_TOKEN_LEN and token not in _STOPWORDS
    }


def sentences(text: str) -> list[str]:
    return [part.strip() for part in _SENTENCE_SPLIT.split(text) if part.strip()]


class MockGroundedProvider:
    name = "mock"

    async def reply(
        self,
        *,
        system_prompt: str,
        messages: list[dict],
        lesson_content: str,
        lesson_title: str,
        question: str,
    ) -> TutorReply:
        question_tokens = tokens(question)
        ranked: list[tuple[int, str]] = []
        for sentence in sentences(lesson_content):
            overlap = len(question_tokens & tokens(sentence))
            if overlap:
                ranked.append((overlap, sentence))
        ranked.sort(key=lambda item: item[0], reverse=True)

        if not ranked or (len(question_tokens) >= 4 and ranked[0][0] < 2):
            return TutorReply(
                text=(
                    "هذا السؤال خارج ما يغطيه هذا الدرس، ولا أملك معلومة معتمدة عنه، "
                    "لذلك لن أخمّن. يمكننا بدلًا من ذلك مناقشة ما ورد في الدرس: "
                    f"«{lesson_title}». اسألني عن أسبابه أو أحداثه أو نتائجه كما وردت في المحتوى."
                ),
                grounding="declined_redirect",
            )

        selected = [sentence for _, sentence in ranked[:2]]
        body = " ".join(selected)
        return TutorReply(
            text=(
                "وفقًا لمحتوى الدرس المعتمد: "
                f"{body}\n\n"
                "هذه معلومات مأخوذة من الدرس. هل تريد أن أشرحها بأسلوب أبسط؟"
            ),
            grounding="sourced",
        )

    async def summarize(
        self, *, existing_summary: str | None, transcript_slice: list[dict], lesson_title: str
    ) -> str:
        topics: list[str] = []
        for message in transcript_slice:
            if message["role"] != "student":
                continue
            cleaned = re.sub(r"\s+", " ", message["content"]).strip()
            if cleaned:
                topics.append(cleaned[:90])
        if not topics:
            return existing_summary or ""
        joined = "؛ ".join(topics[-3:])
        fresh = f"تناول الطالب في درس «{lesson_title}»: {joined}."
        # The summary is re-sent on every request, so it must stay short: keep
        # only the newest part instead of growing forever.
        combined = f"{existing_summary} {fresh}" if existing_summary else fresh
        if len(combined) > _MAX_SUMMARY_CHARS:
            combined = "…" + combined[-_MAX_SUMMARY_CHARS:]
        return combined.strip()
