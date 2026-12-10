"""Curriculum versions and structure routes (002 T038, contracts/api.md)."""

from __future__ import annotations

import uuid

from app.api.admin.paging import PageParams, page
from app.api.admin.schemas import (
    Created,
    LessonIn,
    LessonOrderIn,
    LessonPatch,
    OfferingIn,
    OfferingSubjectIn,
    PrerequisiteIn,
    TermIn,
    TermPatch,
    UnitIn,
    UnitOrderIn,
    UnitPatch,
    VersionCopyIn,
    VersionIn,
    VersionOut,
)
from app.core.deps import admin_write_session, get_db, require_admin
from app.modules.admin.models import AdminUser
from app.modules.curriculum import structure, versions
from app.modules.curriculum.models import CurriculumVersion
from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(tags=["admin-structure"])
Admin = Depends(require_admin)
Write = Depends(admin_write_session)


def _version(row: CurriculumVersion) -> VersionOut:
    return VersionOut(
        id=row.id,
        curriculum_id=row.curriculum_id,
        version_label=row.version_label,
        status=row.status,
        copied_from_version_id=row.copied_from_version_id,
        activated_at=row.activated_at,
        archived_at=row.archived_at,
    )


@router.get("/curricula/{curriculum_id}/versions")
async def list_versions(
    curriculum_id: uuid.UUID,
    params: PageParams = Depends(),
    session: AsyncSession = Depends(get_db),
) -> dict:
    rows = await versions.list_versions(session, curriculum_id)
    return page(rows, params, text=lambda r: f"{r.version_label} {r.status}", render=_version)


@router.post("/curricula/{curriculum_id}/versions", status_code=201, response_model=VersionOut)
async def create_version(
    curriculum_id: uuid.UUID,
    payload: VersionIn,
    admin: AdminUser = Admin,
    session: AsyncSession = Write,
) -> VersionOut:
    return _version(
        await versions.create_draft(session, admin.user_id, curriculum_id, payload.version_label)
    )


@router.post("/curriculum-versions/{version_id}/copy", status_code=201, response_model=VersionOut)
async def copy_version(
    version_id: uuid.UUID,
    payload: VersionCopyIn,
    admin: AdminUser = Admin,
    session: AsyncSession = Write,
) -> VersionOut:
    return _version(
        await versions.copy_version(
            session, admin.user_id, version_id, payload.version_label, payload.academic_year_id
        )
    )


@router.post("/curriculum-versions/{version_id}/activate", response_model=VersionOut)
async def activate(
    version_id: uuid.UUID, admin: AdminUser = Admin, session: AsyncSession = Write
) -> VersionOut:
    return _version(await versions.activate(session, admin.user_id, version_id))


@router.post("/curriculum-versions/{version_id}/archive", response_model=VersionOut)
async def archive(
    version_id: uuid.UUID, admin: AdminUser = Admin, session: AsyncSession = Write
) -> VersionOut:
    return _version(await versions.archive(session, admin.user_id, version_id))


@router.get("/curriculum-versions/{version_id}/tree")
async def tree(version_id: uuid.UUID, session: AsyncSession = Depends(get_db)) -> dict:
    return await versions.tree(session, version_id)


# --- structure (draft only) ------------------------------------------------------------


@router.post("/curriculum-versions/{version_id}/offerings", status_code=201, response_model=Created)
async def create_offering(
    version_id: uuid.UUID,
    payload: OfferingIn,
    admin: AdminUser = Admin,
    session: AsyncSession = Write,
) -> Created:
    row = await structure.create_offering(
        session, admin.user_id, version_id, payload.academic_year_id, payload.grade_id
    )
    return Created(id=row.id)


@router.post("/offerings/{offering_id}/terms", status_code=201, response_model=Created)
async def create_term(
    offering_id: uuid.UUID, payload: TermIn, admin: AdminUser = Admin, session: AsyncSession = Write
) -> Created:
    row = await structure.create_term(
        session,
        admin.user_id,
        offering_id,
        payload.label_ar,
        payload.sequence,
        payload.starts_on,
        payload.ends_on,
    )
    return Created(id=row.id)


@router.patch("/offering-terms/{term_id}", response_model=Created)
async def update_term(
    term_id: uuid.UUID, payload: TermPatch, admin: AdminUser = Admin, session: AsyncSession = Write
) -> Created:
    row = await structure.update_term(
        session,
        admin.user_id,
        term_id,
        label_ar=payload.label_ar,
        starts_on=payload.starts_on,
        ends_on=payload.ends_on,
    )
    return Created(id=row.id)


@router.delete("/offering-terms/{term_id}", status_code=204)
async def delete_term(
    term_id: uuid.UUID, admin: AdminUser = Admin, session: AsyncSession = Write
) -> Response:
    await structure.delete_term(session, admin.user_id, term_id)
    return Response(status_code=204)


@router.post("/offering-terms/{term_id}/subjects", status_code=201, response_model=Created)
async def add_subject(
    term_id: uuid.UUID,
    payload: OfferingSubjectIn,
    admin: AdminUser = Admin,
    session: AsyncSession = Write,
) -> Created:
    row = await structure.add_subject_to_term(
        session, admin.user_id, term_id, payload.subject_id, payload.sequence
    )
    return Created(id=row.id)


@router.delete("/offering-subjects/{link_id}", status_code=204)
async def remove_subject(
    link_id: uuid.UUID, admin: AdminUser = Admin, session: AsyncSession = Write
) -> Response:
    await structure.remove_subject_from_term(session, admin.user_id, link_id)
    return Response(status_code=204)


@router.post("/offering-subjects/{link_id}/units", status_code=201, response_model=Created)
async def create_unit(
    link_id: uuid.UUID, payload: UnitIn, admin: AdminUser = Admin, session: AsyncSession = Write
) -> Created:
    row = await structure.create_unit(
        session, admin.user_id, link_id, payload.title_ar, payload.sequence
    )
    return Created(id=row.id)


@router.patch("/units/{unit_id}", response_model=Created)
async def update_unit(
    unit_id: uuid.UUID, payload: UnitPatch, admin: AdminUser = Admin, session: AsyncSession = Write
) -> Created:
    row = await structure.update_unit(session, admin.user_id, unit_id, payload.title_ar)
    return Created(id=row.id)


@router.delete("/units/{unit_id}", status_code=204)
async def delete_unit(
    unit_id: uuid.UUID, admin: AdminUser = Admin, session: AsyncSession = Write
) -> Response:
    await structure.delete_unit(session, admin.user_id, unit_id)
    return Response(status_code=204)


@router.put("/offering-subjects/{link_id}/unit-order", status_code=204)
async def unit_order(
    link_id: uuid.UUID,
    payload: UnitOrderIn,
    admin: AdminUser = Admin,
    session: AsyncSession = Write,
) -> Response:
    await structure.reorder_units(session, admin.user_id, link_id, payload.unit_ids)
    return Response(status_code=204)


@router.post("/units/{unit_id}/lessons", status_code=201, response_model=Created)
async def create_lesson(
    unit_id: uuid.UUID, payload: LessonIn, admin: AdminUser = Admin, session: AsyncSession = Write
) -> Created:
    row = await structure.create_lesson(
        session, admin.user_id, unit_id, payload.title, payload.slug, payload.sequence
    )
    return Created(id=row.id)


@router.patch("/lessons/{lesson_id}", response_model=Created)
async def update_lesson(
    lesson_id: uuid.UUID,
    payload: LessonPatch,
    admin: AdminUser = Admin,
    session: AsyncSession = Write,
) -> Created:
    row = await structure.update_lesson(
        session, admin.user_id, lesson_id, title=payload.title, slug=payload.slug
    )
    return Created(id=row.id)


@router.delete("/lessons/{lesson_id}", status_code=204)
async def delete_lesson(
    lesson_id: uuid.UUID, admin: AdminUser = Admin, session: AsyncSession = Write
) -> Response:
    await structure.delete_lesson(session, admin.user_id, lesson_id)
    return Response(status_code=204)


@router.put("/units/{unit_id}/lesson-order", status_code=204)
async def lesson_order(
    unit_id: uuid.UUID,
    payload: LessonOrderIn,
    admin: AdminUser = Admin,
    session: AsyncSession = Write,
) -> Response:
    await structure.reorder_lessons(session, admin.user_id, unit_id, payload.lesson_ids)
    return Response(status_code=204)


@router.post("/lessons/{lesson_id}/prerequisites", status_code=201, response_model=Created)
async def add_prerequisite(
    lesson_id: uuid.UUID,
    payload: PrerequisiteIn,
    admin: AdminUser = Admin,
    session: AsyncSession = Write,
) -> Created:
    row = await structure.add_prerequisite(
        session, admin.user_id, lesson_id, payload.prerequisite_lesson_id, payload.kind
    )
    return Created(id=row.id)


@router.delete("/lesson-prerequisites/{prerequisite_id}", status_code=204)
async def remove_prerequisite(
    prerequisite_id: uuid.UUID, admin: AdminUser = Admin, session: AsyncSession = Write
) -> Response:
    await structure.remove_prerequisite(session, admin.user_id, prerequisite_id)
    return Response(status_code=204)
