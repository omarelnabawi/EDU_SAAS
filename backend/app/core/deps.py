"""Shared FastAPI dependencies."""

from __future__ import annotations

from collections.abc import AsyncIterator

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import Database
from app.core.security import AuthenticatedUser, current_user
from app.core.settings import Settings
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
