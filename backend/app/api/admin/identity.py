"""Admin identity routes: /admin/me, /admin/admins (002 US1, T018)."""

from __future__ import annotations

import uuid

from app.api.admin.paging import PageParams, page
from app.api.admin.schemas import AdminList, AdminMe, AdminOut, GrantAdmin
from app.core.deps import admin_write_session, get_db, require_admin
from app.modules.admin import service
from app.modules.admin.models import AdminUser
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(tags=["admin"])


def _out(row: AdminUser) -> AdminOut:
    return AdminOut(
        user_id=row.user_id,
        email=row.email,
        granted_by=row.granted_by,
        granted_at=row.granted_at,
        revoked_by=row.revoked_by,
        revoked_at=row.revoked_at,
        is_active=row.is_active,
    )


@router.get("/me", response_model=AdminMe)
async def admin_me(admin: AdminUser = Depends(require_admin)) -> AdminMe:
    return AdminMe(user_id=admin.user_id, email=admin.email)


@router.get("/admins", response_model=AdminList)
async def list_admins(
    params: PageParams = Depends(), session: AsyncSession = Depends(get_db)
) -> AdminList:
    rows = await service.list_admins(session)
    return AdminList(**page(rows, params, text=lambda r: r.email, render=_out))


@router.post("/admins", response_model=AdminOut, status_code=201)
async def grant_admin(
    payload: GrantAdmin,
    admin: AdminUser = Depends(require_admin),
    session: AsyncSession = Depends(admin_write_session),
) -> AdminOut:
    row = await service.grant_admin(
        session, actor=admin.user_id, user_id=payload.user_id, email=str(payload.email)
    )
    await session.flush()
    return _out(row)


@router.post("/admins/{user_id}/revoke", response_model=AdminOut)
async def revoke_admin(
    user_id: uuid.UUID,
    admin: AdminUser = Depends(require_admin),
    session: AsyncSession = Depends(admin_write_session),
) -> AdminOut:
    row = await service.revoke_admin(session, actor=admin.user_id, user_id=user_id)
    await session.flush()
    return _out(row)
