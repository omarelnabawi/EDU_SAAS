"""`?q=&limit=&cursor=` for admin lists (contracts/api.md "Admin conventions", T064).

Reference lists are small, so filtering happens on the loaded rows; the cursor is
an opaque offset string. Large lists (students, audit log) page in SQL instead.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

from fastapi import Query


class PageParams:
    def __init__(
        self,
        q: str = "",
        limit: int = Query(default=100, ge=1, le=100),
        cursor: str | None = None,
    ) -> None:
        self.q = q.strip().lower()
        self.limit = limit
        self.offset = int(cursor) if cursor and cursor.isdigit() else 0


def page[T](
    rows: Sequence[T],
    params: PageParams,
    *,
    text: Callable[[T], str],
    render: Callable[[T], Any],
) -> dict:
    matched = [row for row in rows if not params.q or params.q in text(row).lower()]
    window = matched[params.offset : params.offset + params.limit]
    more = params.offset + params.limit < len(matched)
    return {
        "items": [render(row) for row in window],
        "next_cursor": str(params.offset + params.limit) if more else None,
    }
