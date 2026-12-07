import pytest
from app.modules.tutor.mock import MockGroundedProvider

LESSON = (
    "في السادس من أكتوبر عام 1973 عبرت القوات المصرية قناة السويس. "
    "أصدر مجلس الأمن القرار 338 في الثاني والعشرين من أكتوبر عام 1973."
)


@pytest.mark.asyncio
async def test_in_lesson_question_is_sourced() -> None:
    provider = MockGroundedProvider()
    reply = await provider.reply(
        system_prompt="",
        messages=[],
        lesson_content=LESSON,
        lesson_title="حرب أكتوبر 1973",
        question="متى عبرت القوات المصرية قناة السويس؟",
    )
    assert reply.grounding == "sourced"
    assert "قناة السويس" in reply.text


@pytest.mark.asyncio
async def test_out_of_lesson_question_declines_and_redirects() -> None:
    provider = MockGroundedProvider()
    reply = await provider.reply(
        system_prompt="",
        messages=[],
        lesson_content=LESSON,
        lesson_title="حرب أكتوبر 1973",
        question="ما هي عاصمة أستراليا؟",
    )
    assert reply.grounding == "declined_redirect"
    assert "خارج" in reply.text
    assert "حرب أكتوبر" in reply.text


@pytest.mark.asyncio
async def test_summary_is_extractive_only() -> None:
    provider = MockGroundedProvider()
    summary = await provider.summarize(
        existing_summary=None,
        transcript_slice=[
            {"role": "student", "content": "لماذا عبرت القوات القناة؟"},
            {"role": "tutor", "content": "وفقًا للدرس..."},
        ],
        lesson_title="حرب أكتوبر 1973",
    )
    assert "حرب أكتوبر" in summary
    assert "القناة" in summary
