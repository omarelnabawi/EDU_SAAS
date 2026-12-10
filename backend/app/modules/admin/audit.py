"""Write audit rows in the caller's transaction (FR-019, FR-028)."""

from __future__ import annotations

import re
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.admin.models import AdminAuditLog

# Never store tokens, secrets or learning content in the audit trail (FR-005).
_FORBIDDEN_KEY = re.compile(r"token|secret|password|content|message|summary|key", re.IGNORECASE)


def _clean(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            str(key): _clean(item)
            for key, item in value.items()
            if not _FORBIDDEN_KEY.search(str(key))
        }
    if isinstance(value, list | tuple):
        return [_clean(item) for item in value]
    if isinstance(value, uuid.UUID):
        return str(value)
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return value


def sanitize_changes(changes: dict[str, Any] | None) -> dict[str, Any]:
    cleaned = _clean(changes or {})
    return cleaned if isinstance(cleaned, dict) else {}


async def record_audit(
    session: AsyncSession,
    *,
    actor_user_id: uuid.UUID,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID | str,
    changes: dict[str, Any] | None = None,
) -> AdminAuditLog:
    row = AdminAuditLog(
        actor_user_id=actor_user_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        changes=sanitize_changes(changes),
    )
    session.add(row)
    return row
