"""Shared FastAPI dependencies."""

from __future__ import annotations

from collections.abc import AsyncIterator

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import Database
from app.core.errors import admin_required
from app.core.security import AuthenticatedUser, current_user
from app.core.settings import Settings
from app.modules.admin.models import AdminUser
from app.modules.admin.service import get_active_admin
from app.modules.identity.models import Student
from app.modules.identity.service import get_or_create_student


def settings_of(request: Request) -> Settings:
    return request.app.state.settings


async def get_db(request: Request) -> AsyncIterator[AsyncSession]:
    database: Database = request.app.state.db
    async with database.session() as session:
        yield session


async def get_student(
    session: AsyncSession = Depends(get_db),
    user: AuthenticatedUser = Depends(current_user),
) -> Student:
    return await get_or_create_student(session, user)


async def commit(session: AsyncSession) -> None:
    await session.commit()


async def require_admin(
    session: AsyncSession = Depends(get_db),
    user: AuthenticatedUser = Depends(current_user),
) -> AdminUser:
    """Admin = an active `admin_users` row for the verified subject (002 FR-001, R-7).

    The token's `role` claim is ignored, and no student row is created here.
    """
    admin = await get_active_admin(session, user.user_id)
    if admin is None:
        raise admin_required()
    return admin


async def admin_write_session(
    session: AsyncSession = Depends(get_db),
) -> AsyncIterator[AsyncSession]:
    """One transaction per admin write request: commit on success, else roll back."""
    try:
        yield session
    except Exception:
        await session.rollback()
        raise
    else:
        await session.commit()
