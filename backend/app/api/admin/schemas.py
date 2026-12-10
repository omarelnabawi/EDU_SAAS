"""Pydantic shapes for the admin API (002 contracts/api.md)."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, EmailStr, Field


class AdminMe(BaseModel):
    user_id: uuid.UUID
    email: str
    is_admin: bool = True


class AdminOut(BaseModel):
    user_id: uuid.UUID
    email: str
    granted_by: uuid.UUID | None
    granted_at: datetime
    revoked_by: uuid.UUID | None
    revoked_at: datetime | None
    is_active: bool


class AdminList(BaseModel):
    items: list[AdminOut]
    next_cursor: str | None = None


class GrantAdmin(BaseModel):
    user_id: uuid.UUID
    email: EmailStr


class AuditOut(BaseModel):
    id: uuid.UUID
    actor_user_id: uuid.UUID
    action: str
    entity_type: str
    entity_id: str
    changes: dict[str, Any]
    created_at: datetime


class AuditList(BaseModel):
    items: list[AuditOut]
    next_cursor: str | None = None


class Page(BaseModel):
    limit: int = Field(default=50, ge=1, le=100)


# --- reference data (T038) ----------------------------------------------------------


class CountryIn(BaseModel):
    code: str = Field(min_length=2, max_length=8)
    name_ar: str = Field(min_length=1, max_length=120)


class NameIn(BaseModel):
    name_ar: str = Field(min_length=1, max_length=160)


class CountryOut(BaseModel):
    id: uuid.UUID
    code: str
    name_ar: str
    is_archived: bool


class CurriculumIn(BaseModel):
    country_id: uuid.UUID
    name_ar: str = Field(min_length=1, max_length=160)


class CurriculumOut(BaseModel):
    id: uuid.UUID
    country_id: uuid.UUID
    name_ar: str
    is_archived: bool


class YearIn(BaseModel):
    label: str = Field(min_length=1, max_length=40)
    starts_on: date
    ends_on: date


class YearOut(BaseModel):
    id: uuid.UUID
    label: str
    starts_on: date
    ends_on: date
    is_current: bool


class GradeIn(BaseModel):
    label: str = Field(min_length=1, max_length=80)
    stage: str = "preparatory"
    sort_order: int = 0


class GradeOut(BaseModel):
    id: uuid.UUID
    label: str
    stage: str
    sort_order: int


class SubjectIn(BaseModel):
    code: str = Field(min_length=1, max_length=40)
    label: str = Field(min_length=1, max_length=120)


class SubjectOut(BaseModel):
    id: uuid.UUID
    code: str | None
    label: str


# --- versions and structure (T038) ---------------------------------------------------


class VersionIn(BaseModel):
    version_label: str = Field(min_length=1, max_length=80)


class VersionCopyIn(BaseModel):
    version_label: str = Field(min_length=1, max_length=80)
    academic_year_id: uuid.UUID | None = None


class VersionOut(BaseModel):
    id: uuid.UUID
    curriculum_id: uuid.UUID
    version_label: str
    status: str
    copied_from_version_id: uuid.UUID | None
    activated_at: datetime | None
    archived_at: datetime | None


class OfferingIn(BaseModel):
    academic_year_id: uuid.UUID
    grade_id: uuid.UUID


class TermIn(BaseModel):
    label_ar: str = Field(min_length=1, max_length=80)
    sequence: int = Field(ge=1)
    starts_on: date
    ends_on: date


class TermPatch(BaseModel):
    label_ar: str | None = Field(default=None, max_length=80)
    starts_on: date | None = None
    ends_on: date | None = None


class OfferingSubjectIn(BaseModel):
    subject_id: uuid.UUID
    sequence: int = Field(default=1, ge=0)


class UnitIn(BaseModel):
    title_ar: str = Field(min_length=1, max_length=200)
    sequence: int = Field(ge=1)


class UnitPatch(BaseModel):
    title_ar: str = Field(min_length=1, max_length=200)


class LessonIn(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    slug: str = Field(min_length=1, max_length=160, pattern=r"^[a-z0-9][a-z0-9-]*$")
    sequence: int = Field(ge=1)


class LessonPatch(BaseModel):
    title: str | None = Field(default=None, max_length=300)
    slug: str | None = Field(default=None, max_length=160, pattern=r"^[a-z0-9][a-z0-9-]*$")


class OrderIn(BaseModel):
    ids: list[uuid.UUID] = Field(min_length=1)


class LessonOrderIn(BaseModel):
    lesson_ids: list[uuid.UUID] = Field(min_length=1)


class UnitOrderIn(BaseModel):
    unit_ids: list[uuid.UUID] = Field(min_length=1)


class PrerequisiteIn(BaseModel):
    prerequisite_lesson_id: uuid.UUID
    kind: str = "required"


class Created(BaseModel):
    id: uuid.UUID
