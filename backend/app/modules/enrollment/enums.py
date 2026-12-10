"""Enumerations mirroring the CHECK constraints of 002 (kept in sync by a test)."""

from __future__ import annotations

from enum import StrEnum


class EnrollmentStatus(StrEnum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    CLOSED = "closed"
    TRANSFERRED = "transferred"


OPEN_STATUSES = (EnrollmentStatus.ACTIVE, EnrollmentStatus.SUSPENDED)


class HistoryAction(StrEnum):
    CREATED = "created"
    SUSPENDED = "suspended"
    REACTIVATED = "reactivated"
    CLOSED = "closed"
    TERM_CHANGED = "term_changed"
    TRANSFERRED_OUT = "transferred_out"
    TRANSFERRED_IN = "transferred_in"
    MIGRATED = "migrated"


class TransferStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
