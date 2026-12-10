"""Read-only audit log (002 T019, FR-028)."""

from __future__ import annotations

import uuid

from app.api.admin.schemas import AuditList, AuditOut
from app.core.deps import get_db
from app.modules.admin.models import AdminAuditLog
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(tags=["admin"])


@router.get("/audit-log", response_model=AuditList)
async def audit_log(
    entity_type: str | None = None,
    entity_id: str | None = None,
    actor: uuid.UUID | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    cursor: str | None = None,
    session: AsyncSession = Depends(get_db),
) -> AuditList:
    query = select(AdminAuditLog).order_by(AdminAuditLog.created_at.desc(), AdminAuditLog.id.desc())
    if entity_type:
        query = query.where(AdminAuditLog.entity_type == entity_type)
    if entity_id:
        query = query.where(AdminAuditLog.entity_id == entity_id)
    if actor:
        query = query.where(AdminAuditLog.actor_user_id == actor)
    offset = int(cursor) if cursor and cursor.isdigit() else 0
    rows = list((await session.execute(query.offset(offset).limit(limit + 1))).scalars().all())
    more = len(rows) > limit
    items = [
        AuditOut(
            id=row.id,
            actor_user_id=row.actor_user_id,
            action=row.action,
            entity_type=row.entity_type,
            entity_id=row.entity_id,
            changes=row.changes,
            created_at=row.created_at,
        )
        for row in rows[:limit]
    ]
    return AuditList(items=items, next_cursor=str(offset + limit) if more else None)
