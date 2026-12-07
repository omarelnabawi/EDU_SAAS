"""Conversations module: transcripts, memory, sessions, and learning profile."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.base import Base, JSONType, TimestampMixin, utcnow


class Conversation(Base, TimestampMixin):
    __tablename__ = "conversations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("students.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    lesson_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("lesson_versions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    academic_context_snapshot: Mapped[dict[str, Any]] = mapped_column(
        JSONType, nullable=False, default=dict
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open")
    exchange_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    last_activity_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint("status IN ('open', 'ended')", name="ck_conversations_status"),
        CheckConstraint("exchange_count >= 0", name="ck_conversations_exchange_count"),
    )


class Message(Base, TimestampMixin):
    __tablename__ = "messages"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("conversations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    grounding: Mapped[str | None] = mapped_column(String(32), nullable=True)

    __table_args__ = (
        UniqueConstraint("conversation_id", "sequence", name="uq_message_conversation_sequence"),
        CheckConstraint("role IN ('student', 'tutor')", name="ck_messages_role"),
        CheckConstraint("sequence > 0", name="ck_messages_sequence_positive"),
        CheckConstraint(
            "grounding IS NULL OR grounding IN "
            "('sourced', 'generated', 'declined_redirect', 'fictional_labelled')",
            name="ck_messages_grounding",
        ),
    )


class RollingSummary(Base, TimestampMixin):
    __tablename__ = "rolling_summaries"

    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("conversations.id", ondelete="RESTRICT"), primary_key=True
    )
    summary_text: Mapped[str] = mapped_column(Text, nullable=False)
    covered_through_sequence: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class ConversationSession(Base, TimestampMixin):
    __tablename__ = "conversation_sessions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("conversations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    last_activity_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    end_reason: Mapped[str | None] = mapped_column(String(20), nullable=True)
    profile_written: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    __table_args__ = (
        CheckConstraint(
            "end_reason IS NULL OR end_reason IN ('inactivity', 'signout', 'explicit')",
            name="ck_session_end_reason",
        ),
    )


class LearningProfile(Base, TimestampMixin):
    __tablename__ = "learning_profiles"

    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("students.id", ondelete="RESTRICT"), primary_key=True
    )
    profile_json: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False, default=dict)
    last_session_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    last_updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
