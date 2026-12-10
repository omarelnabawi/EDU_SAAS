"""Admin identity: one-time bootstrap, grant and revoke (002 US1, R-7, FR-001..004)."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.base import utcnow
from app.core.errors import ApiError, Conflict, admin_not_found, last_admin
from app.modules.admin.audit import record_audit
from app.modules.admin.models import SYSTEM_ACTOR_ID, AdminUser


class BootstrapRefused(Exception):
    """An admin already exists; bootstrap may run only once."""


async def get_active_admin(session: AsyncSession, user_id: uuid.UUID) -> AdminUser | None:
    return (
        await session.execute(
            select(AdminUser).where(AdminUser.user_id == user_id, AdminUser.revoked_at.is_(None))
        )
    ).scalar_one_or_none()


async def bootstrap_first_admin(
    session: AsyncSession, *, user_id: uuid.UUID, email: str
) -> AdminUser:
    """Create the very first admin. Refuses if any admin row (even revoked) exists."""
    if session.bind is not None and session.bind.dialect.name == "postgresql":
        await session.execute(text("LOCK TABLE admin_users IN EXCLUSIVE MODE"))
    existing = (await session.execute(select(func.count()).select_from(AdminUser))).scalar_one()
    if existing:
        raise BootstrapRefused("an admin already exists; use the admin UI to grant more")
    admin = AdminUser(user_id=user_id, email=email.strip().lower(), granted_by=None)
    session.add(admin)
    await record_audit(
        session,
        actor_user_id=SYSTEM_ACTOR_ID,
        action="admin.bootstrap",
        entity_type="admin_user",
        entity_id=user_id,
        changes={"email": admin.email},
    )
    return admin


async def list_admins(session: AsyncSession) -> list[AdminUser]:
    return list(
        (
            await session.execute(
                select(AdminUser).order_by(AdminUser.revoked_at.is_not(None), AdminUser.granted_at)
            )
        )
        .scalars()
        .all()
    )


async def grant_admin(
    session: AsyncSession, *, actor: uuid.UUID, user_id: uuid.UUID, email: str
) -> AdminUser:
    row = await session.get(AdminUser, user_id)
    if row is not None and row.revoked_at is None:
        raise Conflict("duplicate", "هذا المستخدم مسؤول بالفعل.")
    if row is None:
        row = AdminUser(user_id=user_id, email=email.strip().lower(), granted_by=actor)
        session.add(row)
    else:
        row.email = email.strip().lower()
        row.granted_by = actor
        row.granted_at = utcnow()
        row.revoked_by = None
        row.revoked_at = None
    await record_audit(
        session,
        actor_user_id=actor,
        action="admin.grant",
        entity_type="admin_user",
        entity_id=user_id,
        changes={"email": row.email},
    )
    return row


async def revoke_admin(session: AsyncSession, *, actor: uuid.UUID, user_id: uuid.UUID) -> AdminUser:
    active = list(
        (
            await session.execute(
                select(AdminUser).where(AdminUser.revoked_at.is_(None)).with_for_update()
            )
        )
        .scalars()
        .all()
    )
    target = next((row for row in active if row.user_id == user_id), None)
    if target is None:
        if await session.get(AdminUser, user_id) is None:
            raise admin_not_found()
        raise ApiError(409, "already_revoked", "تم سحب صلاحية هذا المسؤول من قبل.")
    if len(active) <= 1:
        raise last_admin()
    target.revoked_by = actor
    target.revoked_at = utcnow()
    await record_audit(
        session,
        actor_user_id=actor,
        action="admin.revoke",
        entity_type="admin_user",
        entity_id=user_id,
        changes={"email": target.email},
    )
    return target
