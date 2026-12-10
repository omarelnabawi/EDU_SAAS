"""Enumerations mirroring the CHECK constraints of 002 (kept in sync by a test)."""

from __future__ import annotations

from enum import StrEnum


class VersionStatus(StrEnum):
    DRAFT = "draft"
    ACTIVE = "active"
    ARCHIVED = "archived"


class PrerequisiteKind(StrEnum):
    REQUIRED = "required"
    RECOMMENDED = "recommended"
    RELATED = "related"
