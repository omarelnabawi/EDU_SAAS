"""Declarative base and portable column helpers."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import JSON, DateTime, Uuid, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import TypeEngine

try:  # pragma: no cover - import guard for optional dialect
    from sqlalchemy.dialects.postgresql import JSONB

    _JSON_TYPE: TypeEngine = JSON().with_variant(JSONB(), "postgresql")
except Exception:  # pragma: no cover
    _JSON_TYPE = JSON()


class Base(DeclarativeBase):
    pass


def portable_json() -> TypeEngine:
    """JSON on SQLite, JSONB on PostgreSQL."""
    return JSON().with_variant(JSONB(), "postgresql")


def new_uuid() -> uuid.UUID:
    return uuid.uuid4()


def utcnow() -> datetime:
    return datetime.now(UTC)


def aware(value: datetime) -> datetime:
    """SQLite returns naive datetimes; normalise before comparisons."""
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


JSONType = _JSON_TYPE


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
        server_default=func.now(),
    )


__all__ = [
    "Base",
    "TimestampMixin",
    "Uuid",
    "JSONType",
    "new_uuid",
    "utcnow",
    "aware",
]
