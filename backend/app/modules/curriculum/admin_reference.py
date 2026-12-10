"""Reference data for admins: countries, curricula, academic years, grades, subjects.

002 T033. Every write is audited in the caller's transaction.
"""

from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import admin_not_found, from_integrity_error, unprocessable
from app.modules.admin.audit import record_audit
from app.modules.curriculum.models import AcademicYear, Country, Curriculum, Grade, Subject


async def save(session: AsyncSession) -> None:
    """Flush now so constraint violations map to their contract error codes."""
    try:
        await session.flush()
    except IntegrityError as exc:
        raise from_integrity_error(exc) from exc


async def _get(session: AsyncSession, model, entity_id: uuid.UUID):
    row = await session.get(model, entity_id)
    if row is None:
        raise admin_not_found()
    return row


# --- countries -----------------------------------------------------------------


async def list_countries(session: AsyncSession) -> list[Country]:
    return list((await session.execute(select(Country).order_by(Country.name_ar))).scalars())


async def create_country(
    session: AsyncSession, actor: uuid.UUID, code: str, name_ar: str
) -> Country:
    row = Country(code=code.strip().upper(), name_ar=name_ar.strip())
    session.add(row)
    await save(session)
    await record_audit(
        session,
        actor_user_id=actor,
        action="country.create",
        entity_type="country",
        entity_id=row.id,
        changes={"code": row.code, "name_ar": row.name_ar},
    )
    return row


async def rename_country(
    session: AsyncSession, actor: uuid.UUID, country_id: uuid.UUID, name_ar: str
) -> Country:
    row = await _get(session, Country, country_id)
    before = row.name_ar
    row.name_ar = name_ar.strip()
    await save(session)
    await record_audit(
        session,
        actor_user_id=actor,
        action="country.rename",
        entity_type="country",
        entity_id=row.id,
        changes={"name_ar": [before, row.name_ar]},
    )
    return row


async def archive_country(
    session: AsyncSession, actor: uuid.UUID, country_id: uuid.UUID
) -> Country:
    row = await _get(session, Country, country_id)
    row.is_archived = True
    await record_audit(
        session,
        actor_user_id=actor,
        action="country.archive",
        entity_type="country",
        entity_id=row.id,
    )
    return row


# --- curricula -----------------------------------------------------------------


async def list_curricula(session: AsyncSession, country_id: uuid.UUID | None) -> list[Curriculum]:
    query = select(Curriculum).order_by(Curriculum.name_ar)
    if country_id:
        query = query.where(Curriculum.country_id == country_id)
    return list((await session.execute(query)).scalars())


async def create_curriculum(
    session: AsyncSession, actor: uuid.UUID, country_id: uuid.UUID, name_ar: str
) -> Curriculum:
    await _get(session, Country, country_id)
    row = Curriculum(country_id=country_id, name_ar=name_ar.strip())
    session.add(row)
    await save(session)
    await record_audit(
        session,
        actor_user_id=actor,
        action="curriculum.create",
        entity_type="curriculum",
        entity_id=row.id,
        changes={"name_ar": row.name_ar, "country_id": country_id},
    )
    return row


async def rename_curriculum(
    session: AsyncSession, actor: uuid.UUID, curriculum_id: uuid.UUID, name_ar: str
) -> Curriculum:
    row = await _get(session, Curriculum, curriculum_id)
    before = row.name_ar
    row.name_ar = name_ar.strip()
    await save(session)
    await record_audit(
        session,
        actor_user_id=actor,
        action="curriculum.rename",
        entity_type="curriculum",
        entity_id=row.id,
        changes={"name_ar": [before, row.name_ar]},
    )
    return row


async def archive_curriculum(
    session: AsyncSession, actor: uuid.UUID, curriculum_id: uuid.UUID
) -> Curriculum:
    row = await _get(session, Curriculum, curriculum_id)
    row.is_archived = True
    await record_audit(
        session,
        actor_user_id=actor,
        action="curriculum.archive",
        entity_type="curriculum",
        entity_id=row.id,
    )
    return row


# --- academic years --------------------------------------------------------------


async def list_years(session: AsyncSession) -> list[AcademicYear]:
    return list(
        (
            await session.execute(select(AcademicYear).order_by(AcademicYear.starts_on.desc()))
        ).scalars()
    )


async def create_year(
    session: AsyncSession, actor: uuid.UUID, label: str, starts_on: date, ends_on: date
) -> AcademicYear:
    if ends_on <= starts_on:
        raise unprocessable("year_dates_invalid", "تاريخ نهاية العام يجب أن يكون بعد بدايته.")
    row = AcademicYear(label=label.strip(), starts_on=starts_on, ends_on=ends_on, is_current=False)
    session.add(row)
    await save(session)
    await record_audit(
        session,
        actor_user_id=actor,
        action="academic_year.create",
        entity_type="academic_year",
        entity_id=row.id,
        changes={"label": row.label, "starts_on": starts_on, "ends_on": ends_on},
    )
    return row


async def make_current(session: AsyncSession, actor: uuid.UUID, year_id: uuid.UUID) -> AcademicYear:
    """Unset every other current year, then set this one, in one transaction (FR-031)."""
    row = await _get(session, AcademicYear, year_id)
    previous = [
        y.label
        for y in (
            await session.execute(select(AcademicYear).where(AcademicYear.is_current.is_(True)))
        ).scalars()
    ]
    await session.execute(
        update(AcademicYear)
        .where(AcademicYear.is_current.is_(True), AcademicYear.id != year_id)
        .values(is_current=False)
    )
    await session.flush()
    row.is_current = True
    await save(session)
    await record_audit(
        session,
        actor_user_id=actor,
        action="academic_year.make_current",
        entity_type="academic_year",
        entity_id=row.id,
        changes={"current": [previous, row.label]},
    )
    return row


# --- grades and subjects ----------------------------------------------------------


async def list_grades(session: AsyncSession) -> list[Grade]:
    return list((await session.execute(select(Grade).order_by(Grade.sort_order))).scalars())


async def create_grade(
    session: AsyncSession, actor: uuid.UUID, label: str, stage: str, sort_order: int
) -> Grade:
    row = Grade(label=label.strip(), stage=stage.strip() or "preparatory", sort_order=sort_order)
    session.add(row)
    await save(session)
    await record_audit(
        session,
        actor_user_id=actor,
        action="grade.create",
        entity_type="grade",
        entity_id=row.id,
        changes={"label": row.label},
    )
    return row


async def list_subjects(session: AsyncSession) -> list[Subject]:
    return list((await session.execute(select(Subject).order_by(Subject.label))).scalars())


async def create_subject(session: AsyncSession, actor: uuid.UUID, code: str, label: str) -> Subject:
    row = Subject(code=code.strip().lower(), label=label.strip())
    session.add(row)
    await save(session)
    await record_audit(
        session,
        actor_user_id=actor,
        action="subject.create",
        entity_type="subject",
        entity_id=row.id,
        changes={"code": row.code, "label": row.label},
    )
    return row
