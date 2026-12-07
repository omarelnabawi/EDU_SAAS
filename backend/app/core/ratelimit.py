"""Minimal in-process rate limiting (single-process MVP; documented limitation)."""

from __future__ import annotations

import time
from collections import defaultdict, deque

_WINDOW_SECONDS = 60
_MAX_REQUESTS = 20

_events: dict[str, deque[float]] = defaultdict(deque)


def hit(
    key: str, *, max_requests: int = _MAX_REQUESTS, window: int = _WINDOW_SECONDS
) -> int | None:
    """Record a request. Returns retry_after seconds when the limit is exceeded."""
    now = time.monotonic()
    bucket = _events[key]
    while bucket and now - bucket[0] > window:
        bucket.popleft()
    if len(bucket) >= max_requests:
        return max(1, int(window - (now - bucket[0])) + 1)
    bucket.append(now)
    if len(_events) > 5000:  # pragma: no cover - defensive cleanup
        for stale_key in [k for k, v in _events.items() if not v]:
            _events.pop(stale_key, None)
    return None
