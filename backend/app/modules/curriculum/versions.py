"""Curriculum version lifecycle, deep copy and tree (002 T034, T035, R-6).

draft -> active -> archived only. Structure is editable only while the version is
`draft`, checked under a row lock (FR-012).
"""

from __future__ import annotations

import uuid
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.base import utcnow
from app.core.errors import (
    Conflict,
    admin_not_found,
    invalid_version_transition,
    version_not_draft,
)
from app.modules.admin.audit import record_audit
from app.modules.curriculum.admin_reference import save
from app.modules.curriculum.enums import VersionStatus
from app.modules.curriculum.models import (
    AcademicOffering,
    AcademicYear,
    Curriculum,
    CurriculumVersion,
    Lesson,
    LessonPrerequisite,
    OfferingSubject,
    OfferingTerm,
    Unit,
)
from app.modules.enrollment.enums import OPEN_STATUSES
from app.modules.enrollment.models import Enrollment


async def get_version(session: AsyncSession, version_id: uuid.UUID) -> CurriculumVersion:
    row = await session.get(CurriculumVersion, version_id)
    if row is None:
        raise admin_not_found()
    return row


async def lock_version_for_structure(
    session: AsyncSession, version_id: uuid.UUID
) -> CurriculumVersion:
    """SELECT … FOR UPDATE, then refuse unless the version is a draft (FR-012)."""
    row = (
        await session.execute(
            select(CurriculumVersion).where(CurriculumVersion.id == version_id).with_for_update()
        )
    ).scalar_one_or_none()
    if row is None:
        raise admin_not_found()
    if row.status != VersionStatus.DRAFT:
        raise version_not_draft()
    return row


async def list_versions(session: AsyncSession, curriculum_id: uuid.UUID) -> list[CurriculumVersion]:
    return list(
        (
            await session.execute(
                select(CurriculumVersion)
                .where(CurriculumVersion.curriculum_id == curriculum_id)
                .order_by(CurriculumVersion.created_at)
            )
        ).scalars()
    )


async def create_draft(
    session: AsyncSession, actor: uuid.UUID, curriculum_id: uuid.UUID, version_label: str
) -> CurriculumVersion:
    if await session.get(Curriculum, curriculum_id) is None:
        raise admin_not_found()
    row = CurriculumVersion(
        curriculum_id=curriculum_id, version_label=version_label.strip(), status="draft"
    )
    session.add(row)
    await save(session)
    await record_audit(
        session,
        actor_user_id=actor,
        action="curriculum_version.create",
        entity_type="curriculum_version",
        entity_id=row.id,
        changes={"version_label": row.version_label},
    )
    return row


async def activate(
    session: AsyncSession, actor: uuid.UUID, version_id: uuid.UUID
) -> CurriculumVersion:
    row = await get_version(session, version_id)
    if row.status != VersionStatus.DRAFT:
        raise invalid_version_transition()
    terms = (
        await session.execute(
            select(func.count(OfferingTerm.id))
            .join(AcademicOffering, AcademicOffering.id == OfferingTerm.offering_id)
            .where(AcademicOffering.curriculum_version_id == version_id)
        )
    ).scalar_one()
    if not terms:
        raise Conflict(
            "version_incomplete",
            "لا يمكن تفعيل النسخة قبل إضافة عرض دراسي واحد على الأقل له فصل دراسي.",
        )
    row.status = VersionStatus.ACTIVE
    row.activated_at = utcnow()
    await record_audit(
        session,
        actor_user_id=actor,
        action="curriculum_version.activate",
        entity_type="curriculum_version",
        entity_id=row.id,
        changes={"status": ["draft", "active"]},
    )
    return row


async def archive(
    session: AsyncSession, actor: uuid.UUID, version_id: uuid.UUID
) -> CurriculumVersion:
    row = await get_version(session, version_id)
    if row.status != VersionStatus.ACTIVE:
        raise invalid_version_transition()
    open_enrollments = (
        await session.execute(
            select(func.count(Enrollment.id))
            .join(AcademicOffering, AcademicOffering.id == Enrollment.offering_id)
            .where(
                AcademicOffering.curriculum_version_id == version_id,
                Enrollment.status.in_([status.value for status in OPEN_STATUSES]),
            )
        )
    ).scalar_one()
    if open_enrollments:
        raise Conflict("has_dependants", "لا يمكن أرشفة نسخة يدرس عليها طلاب حاليًا.")
    row.status = VersionStatus.ARCHIVED
    row.archived_at = utcnow()
    await record_audit(
        session,
        actor_user_id=actor,
        action="curriculum_version.archive",
        entity_type="curriculum_version",
        entity_id=row.id,
        changes={"status": ["active", "archived"]},
    )
    return row


async def copy_version(
    session: AsyncSession,
    actor: uuid.UUID,
    source_id: uuid.UUID,
    version_label: str,
    academic_year_id: uuid.UUID | None,
) -> CurriculumVersion:
    """Deep copy into a NEW draft in one transaction; the source is never modified (FR-032).

    With `academic_year_id`, offerings move to that year and term dates are shifted by
    the difference between the two years' start dates. Lesson content is not copied (V4).
    """
    source = await get_version(session, source_id)
    target_year = await session.get(AcademicYear, academic_year_id) if academic_year_id else None
    if academic_year_id and target_year is None:
        raise admin_not_found()

    copy = CurriculumVersion(
        curriculum_id=source.curriculum_id,
        version_label=version_label.strip(),
        status="draft",
        copied_from_version_id=source.id,
    )
    session.add(copy)
    await save(session)

    lesson_map: dict[uuid.UUID, uuid.UUID] = {}
    offerings = (
        (
            await session.execute(
                select(AcademicOffering).where(AcademicOffering.curriculum_version_id == source.id)
            )
        )
        .scalars()
        .all()
    )
    for offering in offerings:
        shift = timedelta(0)
        year_id = offering.academic_year_id
        if target_year is not None:
            old_year = await session.get(AcademicYear, offering.academic_year_id)
            shift = target_year.starts_on - old_year.starts_on if old_year else timedelta(0)
            year_id = target_year.id
        new_offering = AcademicOffering(
            academic_year_id=year_id, grade_id=offering.grade_id, curriculum_version_id=copy.id
        )
        session.add(new_offering)
        await save(session)
        terms = (
            (
                await session.execute(
                    select(OfferingTerm).where(OfferingTerm.offering_id == offering.id)
                )
            )
            .scalars()
            .all()
        )
        for term in terms:
            new_term = OfferingTerm(
                offering_id=new_offering.id,
                label_ar=term.label_ar,
                sequence=term.sequence,
                starts_on=term.starts_on + shift,
                ends_on=term.ends_on + shift,
            )
            session.add(new_term)
            await save(session)
            links = (
                (
                    await session.execute(
                        select(OfferingSubject).where(OfferingSubject.offering_term_id == term.id)
                    )
                )
                .scalars()
                .all()
            )
            for link in links:
                new_link = OfferingSubject(
                    offering_term_id=new_term.id, subject_id=link.subject_id, sequence=link.sequence
                )
                session.add(new_link)
                await save(session)
                units = (
                    (await session.execute(select(Unit).where(Unit.offering_subject_id == link.id)))
                    .scalars()
                    .all()
                )
                for unit in units:
                    new_unit = Unit(
                        offering_subject_id=new_link.id,
                        title_ar=unit.title_ar,
                        sequence=unit.sequence,
                    )
                    session.add(new_unit)
                    await save(session)
                    lessons = (
                        (await session.execute(select(Lesson).where(Lesson.unit_id == unit.id)))
                        .scalars()
                        .all()
                    )
                    for lesson in lessons:
                        new_lesson = Lesson(
                            unit_id=new_unit.id,
                            curriculum_version_id=copy.id,
                            sequence=lesson.sequence,
                            slug=lesson.slug,
                            title=lesson.title,
                            copied_from_lesson_id=lesson.id,
                        )
                        session.add(new_lesson)
                        await save(session)
                        lesson_map[lesson.id] = new_lesson.id

    prerequisites = (
        (
            await session.execute(
                select(LessonPrerequisite).where(
                    LessonPrerequisite.curriculum_version_id == source.id
                )
            )
        )
        .scalars()
        .all()
    )
    for edge in prerequisites:
        if edge.lesson_id in lesson_map and edge.prerequisite_lesson_id in lesson_map:
            session.add(
                LessonPrerequisite(
                    lesson_id=lesson_map[edge.lesson_id],
                    prerequisite_lesson_id=lesson_map[edge.prerequisite_lesson_id],
                    kind=edge.kind,
                    curriculum_version_id=copy.id,
                )
            )
    await save(session)
    await record_audit(
        session,
        actor_user_id=actor,
        action="curriculum_version.copy",
        entity_type="curriculum_version",
        entity_id=copy.id,
        changes={
            "source_id": source.id,
            "academic_year_id": academic_year_id,
            "lessons": len(lesson_map),
        },
    )
    return copy


async def tree(session: AsyncSession, version_id: uuid.UUID) -> dict:
    """offerings -> terms -> subjects -> units -> lessons (+ prerequisites)."""
    from app.modules.curriculum.models import Grade, Subject

    version = await get_version(session, version_id)
    offerings = (
        await session.execute(
            select(AcademicOffering, AcademicYear.label, Grade.label)
            .join(AcademicYear, AcademicYear.id == AcademicOffering.academic_year_id)
            .join(Grade, Grade.id == AcademicOffering.grade_id)
            .where(AcademicOffering.curriculum_version_id == version_id)
            .order_by(AcademicYear.starts_on, Grade.sort_order)
        )
    ).all()
    result: list[dict] = []
    for offering, year_label, grade_label in offerings:
        terms_out = []
        terms = (
            (
                await session.execute(
                    select(OfferingTerm)
                    .where(OfferingTerm.offering_id == offering.id)
                    .order_by(OfferingTerm.sequence)
                )
            )
            .scalars()
            .all()
        )
        for term in terms:
            subjects_out = []
            links = (
                await session.execute(
                    select(OfferingSubject, Subject.label)
                    .join(Subject, Subject.id == OfferingSubject.subject_id)
                    .where(OfferingSubject.offering_term_id == term.id)
                    .order_by(OfferingSubject.sequence)
                )
            ).all()
            for link, subject_label in links:
                units_out = []
                units = (
                    (
                        await session.execute(
                            select(Unit)
                            .where(Unit.offering_subject_id == link.id)
                            .order_by(Unit.sequence)
                        )
                    )
                    .scalars()
                    .all()
                )
                for unit in units:
                    lessons = (
                        (
                            await session.execute(
                                select(Lesson)
                                .where(Lesson.unit_id == unit.id)
                                .order_by(Lesson.sequence)
                            )
                        )
                        .scalars()
                        .all()
                    )
                    units_out.append(
                        {
                            "id": str(unit.id),
                            "title_ar": unit.title_ar,
                            "sequence": unit.sequence,
                            "lessons": [
                                {
                                    "id": str(lesson.id),
                                    "title": lesson.title,
                                    "slug": lesson.slug,
                                    "sequence": lesson.sequence,
                                }
                                for lesson in lessons
                            ],
                        }
                    )
                subjects_out.append(
                    {
                        "id": str(link.id),
                        "subject_id": str(link.subject_id),
                        "label": subject_label,
                        "sequence": link.sequence,
                        "units": units_out,
                    }
                )
            terms_out.append(
                {
                    "id": str(term.id),
                    "label_ar": term.label_ar,
                    "sequence": term.sequence,
                    "starts_on": term.starts_on.isoformat(),
                    "ends_on": term.ends_on.isoformat(),
                    "subjects": subjects_out,
                }
            )
        result.append(
            {
                "id": str(offering.id),
                "academic_year_id": str(offering.academic_year_id),
                "academic_year_label": year_label,
                "grade_id": str(offering.grade_id),
                "grade_label": grade_label,
                "terms": terms_out,
            }
        )
    prerequisites = (
        (
            await session.execute(
                select(LessonPrerequisite).where(
                    LessonPrerequisite.curriculum_version_id == version_id
                )
            )
        )
        .scalars()
        .all()
    )
    return {
        "version": {
            "id": str(version.id),
            "curriculum_id": str(version.curriculum_id),
            "version_label": version.version_label,
            "status": version.status,
            "copied_from_version_id": (
                str(version.copied_from_version_id) if version.copied_from_version_id else None
            ),
        },
        "offerings": result,
        "prerequisites": [
            {
                "id": str(p.id),
                "lesson_id": str(p.lesson_id),
                "prerequisite_lesson_id": str(p.prerequisite_lesson_id),
                "kind": p.kind,
            }
            for p in prerequisites
        ],
    }
