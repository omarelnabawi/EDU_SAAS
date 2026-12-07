import pytest
from app.modules.tutor.mock import _MAX_SUMMARY_CHARS, MockGroundedProvider


@pytest.mark.asyncio
async def test_rolling_summary_stays_bounded() -> None:
    provider = MockGroundedProvider()
    summary: str | None = None
    for round_number in range(40):
        summary = await provider.summarize(
            existing_summary=summary,
            transcript_slice=[{"role": "student", "content": f"سؤال رقم {round_number} " * 8}],
            lesson_title="حرب أكتوبر 1973",
        )
    assert summary is not None
    # +1 for the leading ellipsis marker.
    assert len(summary) <= _MAX_SUMMARY_CHARS + 1
    assert "سؤال رقم 39" in summary  # newest content is kept
