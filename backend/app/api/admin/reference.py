"""Reference data routes (002 T038, contracts/api.md §Reference data)."""

from __future__ import annotations

import uuid

from app.api.admin.paging import PageParams, page
from app.api.admin.schemas import (
    CountryIn,
    CountryOut,
    CurriculumIn,
    CurriculumOut,
    GradeIn,
    GradeOut,
    NameIn,
    SubjectIn,
    SubjectOut,
    YearIn,
    YearOut,
)
from app.core.deps import admin_write_session, get_db, require_admin
from app.modules.admin.models import AdminUser
from app.modules.curriculum import admin_reference as ref
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(tags=["admin-reference"])


def _country(row) -> CountryOut:
    return CountryOut(id=row.id, code=row.code, name_ar=row.name_ar, is_archived=row.is_archived)


def _curriculum(row) -> CurriculumOut:
    return CurriculumOut(
        id=row.id, country_id=row.country_id, name_ar=row.name_ar, is_archived=row.is_archived
    )


def _year(row) -> YearOut:
    return YearOut(
        id=row.id,
        label=row.label,
        starts_on=row.starts_on,
        ends_on=row.ends_on,
        is_current=row.is_current,
    )


@router.get("/countries")
async def countries(
    params: PageParams = Depends(), session: AsyncSession = Depends(get_db)
) -> dict:
    rows = await ref.list_countries(session)
    return page(rows, params, text=lambda r: f"{r.code} {r.name_ar}", render=_country)


@router.post("/countries", status_code=201, response_model=CountryOut)
async def create_country(
    payload: CountryIn,
    admin: AdminUser = Depends(require_admin),
    session: AsyncSession = Depends(admin_write_session),
) -> CountryOut:
    return _country(await ref.create_country(session, admin.user_id, payload.code, payload.name_ar))


@router.patch("/countries/{country_id}", response_model=CountryOut)
async def rename_country(
    country_id: uuid.UUID,
    payload: NameIn,
    admin: AdminUser = Depends(require_admin),
    session: AsyncSession = Depends(admin_write_session),
) -> CountryOut:
    return _country(await ref.rename_country(session, admin.user_id, country_id, payload.name_ar))


@router.post("/countries/{country_id}/archive", response_model=CountryOut)
async def archive_country(
    country_id: uuid.UUID,
    admin: AdminUser = Depends(require_admin),
    session: AsyncSession = Depends(admin_write_session),
) -> CountryOut:
    return _country(await ref.archive_country(session, admin.user_id, country_id))


@router.get("/curricula")
async def curricula(
    country_id: uuid.UUID | None = None,
    params: PageParams = Depends(),
    session: AsyncSession = Depends(get_db),
) -> dict:
    rows = await ref.list_curricula(session, country_id)
    return page(rows, params, text=lambda r: r.name_ar, render=_curriculum)


@router.post("/curricula", status_code=201, response_model=CurriculumOut)
async def create_curriculum(
    payload: CurriculumIn,
    admin: AdminUser = Depends(require_admin),
    session: AsyncSession = Depends(admin_write_session),
) -> CurriculumOut:
    return _curriculum(
        await ref.create_curriculum(session, admin.user_id, payload.country_id, payload.name_ar)
    )


@router.patch("/curricula/{curriculum_id}", response_model=CurriculumOut)
async def rename_curriculum(
    curriculum_id: uuid.UUID,
    payload: NameIn,
    admin: AdminUser = Depends(require_admin),
    session: AsyncSession = Depends(admin_write_session),
) -> CurriculumOut:
    return _curriculum(
        await ref.rename_curriculum(session, admin.user_id, curriculum_id, payload.name_ar)
    )


@router.post("/curricula/{curriculum_id}/archive", response_model=CurriculumOut)
async def archive_curriculum(
    curriculum_id: uuid.UUID,
    admin: AdminUser = Depends(require_admin),
    session: AsyncSession = Depends(admin_write_session),
) -> CurriculumOut:
    return _curriculum(await ref.archive_curriculum(session, admin.user_id, curriculum_id))


@router.get("/academic-years")
async def years(params: PageParams = Depends(), session: AsyncSession = Depends(get_db)) -> dict:
    return page(await ref.list_years(session), params, text=lambda r: r.label, render=_year)


@router.post("/academic-years", status_code=201, response_model=YearOut)
async def create_year(
    payload: YearIn,
    admin: AdminUser = Depends(require_admin),
    session: AsyncSession = Depends(admin_write_session),
) -> YearOut:
    return _year(
        await ref.create_year(
            session, admin.user_id, payload.label, payload.starts_on, payload.ends_on
        )
    )


@router.post("/academic-years/{year_id}/make-current", response_model=YearOut)
async def make_current(
    year_id: uuid.UUID,
    admin: AdminUser = Depends(require_admin),
    session: AsyncSession = Depends(admin_write_session),
) -> YearOut:
    return _year(await ref.make_current(session, admin.user_id, year_id))


@router.get("/grades")
async def grades(params: PageParams = Depends(), session: AsyncSession = Depends(get_db)) -> dict:
    return page(
        await ref.list_grades(session),
        params,
        text=lambda r: r.label,
        render=lambda r: GradeOut(id=r.id, label=r.label, stage=r.stage, sort_order=r.sort_order),
    )


@router.post("/grades", status_code=201, response_model=GradeOut)
async def create_grade(
    payload: GradeIn,
    admin: AdminUser = Depends(require_admin),
    session: AsyncSession = Depends(admin_write_session),
) -> GradeOut:
    row = await ref.create_grade(
        session, admin.user_id, payload.label, payload.stage, payload.sort_order
    )
    return GradeOut(id=row.id, label=row.label, stage=row.stage, sort_order=row.sort_order)


@router.get("/subjects")
async def subjects(params: PageParams = Depends(), session: AsyncSession = Depends(get_db)) -> dict:
    return page(
        await ref.list_subjects(session),
        params,
        text=lambda r: f"{r.code or ''} {r.label}",
        render=lambda r: SubjectOut(id=r.id, code=r.code, label=r.label),
    )


@router.post("/subjects", status_code=201, response_model=SubjectOut)
async def create_subject(
    payload: SubjectIn,
    admin: AdminUser = Depends(require_admin),
    session: AsyncSession = Depends(admin_write_session),
) -> SubjectOut:
    row = await ref.create_subject(session, admin.user_id, payload.code, payload.label)
    return SubjectOut(id=row.id, code=row.code, label=row.label)
