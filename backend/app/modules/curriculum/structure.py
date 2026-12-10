"""Structure inside a DRAFT curriculum version (002 T036, T037; FR-007..FR-014).

Every write first locks the version row and refuses unless it is a draft.
Lessons here are structure only (title, slug, sequence); content is V4.
"""

from __future__ import annotations

import uuid
from collections import deque
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import (
    Conflict,
    admin_not_found,
    has_dependants,
    unprocessable,
)
from app.modules.admin.audit import record_audit
from app.modules.curriculum.admin_reference import save
from app.modules.curriculum.enums import PrerequisiteKind
from app.modules.curriculum.models import (
    AcademicOffering,
    AcademicYear,
    Grade,
    Lesson,
    LessonPrerequisite,
    LessonVersion,
    OfferingSubject,
    OfferingTerm,
    Subject,
    Unit,
)
from app.modules.curriculum.versions import lock_version_for_structure
from app.modules.enrollment.models import Enrollment


async def _get(session: AsyncSession, model, entity_id: uuid.UUID):
    row = await session.get(model, entity_id)
    if row is None:
        raise admin_not_found()
    return row


async def _version_of_offering(session: AsyncSession, offering_id: uuid.UUID) -> uuid.UUID:
    return (await _get(session, AcademicOffering, offering_id)).curriculum_version_id


async def _version_of_term(session: AsyncSession, term_id: uuid.UUID) -> uuid.UUID:
    term = await _get(session, OfferingTerm, term_id)
    return await _version_of_offering(session, term.offering_id)


async def _version_of_link(session: AsyncSession, link_id: uuid.UUID) -> uuid.UUID:
    link = await _get(session, OfferingSubject, link_id)
    return await _version_of_term(session, link.offering_term_id)


async def _version_of_unit(session: AsyncSession, unit_id: uuid.UUID) -> uuid.UUID:
    unit = await _get(session, Unit, unit_id)
    return await _version_of_link(session, unit.offering_subject_id)


async def _audit(session, actor, action, entity_type, entity_id, changes=None) -> None:
    await record_audit(
        session,
        actor_user_id=actor,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        changes=changes,
    )


# --- offerings and terms ------------------------------------------------------------


async def create_offering(
    session: AsyncSession,
    actor: uuid.UUID,
    version_id: uuid.UUID,
    academic_year_id: uuid.UUID,
    grade_id: uuid.UUID,
) -> AcademicOffering:
    await lock_version_for_structure(session, version_id)
    await _get(session, AcademicYear, academic_year_id)
    await _get(session, Grade, grade_id)
    row = AcademicOffering(
        academic_year_id=academic_year_id, grade_id=grade_id, curriculum_version_id=version_id
    )
    session.add(row)
    await save(session)
    await _audit(
        session,
        actor,
        "offering.create",
        "academic_offering",
        row.id,
        {"academic_year_id": academic_year_id, "grade_id": grade_id},
    )
    return row


async def _check_term_dates(
    session: AsyncSession,
    offering: AcademicOffering,
    starts_on: date,
    ends_on: date,
    ignore_term_id: uuid.UUID | None = None,
) -> None:
    year = await _get(session, AcademicYear, offering.academic_year_id)
    if ends_on <= starts_on or starts_on < year.starts_on or ends_on > year.ends_on:
        raise unprocessable(
            "term_dates_invalid", "تواريخ الفصل الدراسي يجب أن تكون داخل العام الدراسي."
        )
    siblings = (
        (await session.execute(select(OfferingTerm).where(OfferingTerm.offering_id == offering.id)))
        .scalars()
        .all()
    )
    for other in siblings:
        if other.id != ignore_term_id and starts_on <= other.ends_on and other.starts_on <= ends_on:
            raise unprocessable(
                "term_dates_invalid", "تواريخ هذا الفصل تتداخل مع فصل آخر في نفس العرض الدراسي."
            )


async def create_term(
    session: AsyncSession,
    actor: uuid.UUID,
    offering_id: uuid.UUID,
    label_ar: str,
    sequence: int,
    starts_on: date,
    ends_on: date,
) -> OfferingTerm:
    offering = await _get(session, AcademicOffering, offering_id)
    await lock_version_for_structure(session, offering.curriculum_version_id)
    await _check_term_dates(session, offering, starts_on, ends_on)
    row = OfferingTerm(
        offering_id=offering_id,
        label_ar=label_ar.strip(),
        sequence=sequence,
        starts_on=starts_on,
        ends_on=ends_on,
    )
    session.add(row)
    await save(session)
    await _audit(
        session,
        actor,
        "offering_term.create",
        "offering_term",
        row.id,
        {"label_ar": row.label_ar, "starts_on": starts_on, "ends_on": ends_on},
    )
    return row


async def update_term(
    session: AsyncSession,
    actor: uuid.UUID,
    term_id: uuid.UUID,
    *,
    label_ar: str | None,
    starts_on: date | None,
    ends_on: date | None,
) -> OfferingTerm:
    row = await _get(session, OfferingTerm, term_id)
    offering = await _get(session, AcademicOffering, row.offering_id)
    await lock_version_for_structure(session, offering.curriculum_version_id)
    new_start, new_end = starts_on or row.starts_on, ends_on or row.ends_on
    await _check_term_dates(session, offering, new_start, new_end, ignore_term_id=row.id)
    if label_ar:
        row.label_ar = label_ar.strip()
    row.starts_on, row.ends_on = new_start, new_end
    await save(session)
    await _audit(
        session,
        actor,
        "offering_term.update",
        "offering_term",
        row.id,
        {"label_ar": row.label_ar, "starts_on": new_start, "ends_on": new_end},
    )
    return row


async def delete_term(session: AsyncSession, actor: uuid.UUID, term_id: uuid.UUID) -> None:
    row = await _get(session, OfferingTerm, term_id)
    await lock_version_for_structure(session, await _version_of_term(session, term_id))
    used = (
        await session.execute(
            select(func.count(OfferingSubject.id)).where(
                OfferingSubject.offering_term_id == term_id
            )
        )
    ).scalar_one()
    enrolled = (
        await session.execute(
            select(func.count(Enrollment.id)).where(Enrollment.active_offering_term_id == term_id)
        )
    ).scalar_one()
    if used or enrolled:
        raise has_dependants()
    await session.delete(row)
    await _audit(session, actor, "offering_term.delete", "offering_term", term_id)


# --- subjects in a term, units -----------------------------------------------------------


async def add_subject_to_term(
    session: AsyncSession,
    actor: uuid.UUID,
    term_id: uuid.UUID,
    subject_id: uuid.UUID,
    sequence: int,
) -> OfferingSubject:
    await lock_version_for_structure(session, await _version_of_term(session, term_id))
    await _get(session, Subject, subject_id)
    row = OfferingSubject(offering_term_id=term_id, subject_id=subject_id, sequence=sequence)
    session.add(row)
    await save(session)
    await _audit(
        session,
        actor,
        "offering_subject.create",
        "offering_subject",
        row.id,
        {"subject_id": subject_id, "offering_term_id": term_id},
    )
    return row


async def remove_subject_from_term(
    session: AsyncSession, actor: uuid.UUID, link_id: uuid.UUID
) -> None:
    row = await _get(session, OfferingSubject, link_id)
    await lock_version_for_structure(session, await _version_of_link(session, link_id))
    if (
        await session.execute(
            select(func.count(Unit.id)).where(Unit.offering_subject_id == link_id)
        )
    ).scalar_one():
        raise has_dependants()
    await session.delete(row)
    await _audit(session, actor, "offering_subject.delete", "offering_subject", link_id)


async def create_unit(
    session: AsyncSession, actor: uuid.UUID, link_id: uuid.UUID, title_ar: str, sequence: int
) -> Unit:
    await lock_version_for_structure(session, await _version_of_link(session, link_id))
    row = Unit(offering_subject_id=link_id, title_ar=title_ar.strip(), sequence=sequence)
    session.add(row)
    await save(session)
    await _audit(session, actor, "unit.create", "unit", row.id, {"title_ar": row.title_ar})
    return row


async def update_unit(
    session: AsyncSession, actor: uuid.UUID, unit_id: uuid.UUID, title_ar: str
) -> Unit:
    row = await _get(session, Unit, unit_id)
    await lock_version_for_structure(session, await _version_of_unit(session, unit_id))
    before = row.title_ar
    row.title_ar = title_ar.strip()
    await save(session)
    await _audit(
        session, actor, "unit.update", "unit", row.id, {"title_ar": [before, row.title_ar]}
    )
    return row


async def delete_unit(session: AsyncSession, actor: uuid.UUID, unit_id: uuid.UUID) -> None:
    row = await _get(session, Unit, unit_id)
    await lock_version_for_structure(session, await _version_of_unit(session, unit_id))
    if (
        await session.execute(select(func.count(Lesson.id)).where(Lesson.unit_id == unit_id))
    ).scalar_one():
        raise has_dependants()
    await session.delete(row)
    await _audit(session, actor, "unit.delete", "unit", unit_id)


async def _reorder(session: AsyncSession, rows: list, ordered_ids: list[uuid.UUID]) -> None:
    """Atomic full reorder; temporary negative sequences avoid UNIQUE clashes."""
    if sorted(map(str, ordered_ids)) != sorted(str(row.id) for row in rows) or len(
        set(ordered_ids)
    ) != len(ordered_ids):
        raise unprocessable("order_mismatch", "يجب أن تحتوي القائمة على كل العناصر مرة واحدة.")
    for index, row in enumerate(rows, start=1):
        row.sequence = -index
    await save(session)
    position = {item: index for index, item in enumerate(ordered_ids, start=1)}
    for row in rows:
        row.sequence = position[row.id]
    await save(session)


async def reorder_units(
    session: AsyncSession, actor: uuid.UUID, link_id: uuid.UUID, unit_ids: list[uuid.UUID]
) -> None:
    await lock_version_for_structure(session, await _version_of_link(session, link_id))
    rows = list(
        (await session.execute(select(Unit).where(Unit.offering_subject_id == link_id))).scalars()
    )
    await _reorder(session, rows, unit_ids)
    await _audit(
        session, actor, "unit.reorder", "offering_subject", link_id, {"unit_ids": unit_ids}
    )


# --- lessons (structure only) ------------------------------------------------------------


async def create_lesson(
    session: AsyncSession,
    actor: uuid.UUID,
    unit_id: uuid.UUID,
    title: str,
    slug: str,
    sequence: int,
) -> Lesson:
    version_id = await _version_of_unit(session, unit_id)
    await lock_version_for_structure(session, version_id)
    row = Lesson(
        unit_id=unit_id,
        curriculum_version_id=version_id,
        title=title.strip(),
        slug=slug.strip().lower(),
        sequence=sequence,
    )
    session.add(row)
    await save(session)
    await _audit(
        session, actor, "lesson.create", "lesson", row.id, {"title": row.title, "slug": row.slug}
    )
    return row


async def update_lesson(
    session: AsyncSession,
    actor: uuid.UUID,
    lesson_id: uuid.UUID,
    *,
    title: str | None,
    slug: str | None,
) -> Lesson:
    row = await _get(session, Lesson, lesson_id)
    await lock_version_for_structure(session, row.curriculum_version_id)
    if title:
        row.title = title.strip()
    if slug:
        row.slug = slug.strip().lower()
    await save(session)
    await _audit(
        session, actor, "lesson.update", "lesson", row.id, {"title": row.title, "slug": row.slug}
    )
    return row


async def delete_lesson(session: AsyncSession, actor: uuid.UUID, lesson_id: uuid.UUID) -> None:
    row = await _get(session, Lesson, lesson_id)
    await lock_version_for_structure(session, row.curriculum_version_id)
    versions = (
        await session.execute(
            select(func.count(LessonVersion.id)).where(LessonVersion.lesson_id == lesson_id)
        )
    ).scalar_one()
    edges = (
        await session.execute(
            select(func.count(LessonPrerequisite.id)).where(
                (LessonPrerequisite.lesson_id == lesson_id)
                | (LessonPrerequisite.prerequisite_lesson_id == lesson_id)
            )
        )
    ).scalar_one()
    copies = (
        await session.execute(
            select(func.count(Lesson.id)).where(Lesson.copied_from_lesson_id == lesson_id)
        )
    ).scalar_one()
    if versions or edges or copies:
        raise has_dependants()
    await session.delete(row)
    await _audit(session, actor, "lesson.delete", "lesson", lesson_id)


async def reorder_lessons(
    session: AsyncSession, actor: uuid.UUID, unit_id: uuid.UUID, lesson_ids: list[uuid.UUID]
) -> None:
    await lock_version_for_structure(session, await _version_of_unit(session, unit_id))
    rows = list((await session.execute(select(Lesson).where(Lesson.unit_id == unit_id))).scalars())
    await _reorder(session, rows, lesson_ids)
    await _audit(session, actor, "lesson.reorder", "unit", unit_id, {"lesson_ids": lesson_ids})


# --- prerequisites (R-5) ----------------------------------------------------------------


def find_cycle_path(
    edges: list[tuple[uuid.UUID, uuid.UUID]], lesson_id: uuid.UUID, prerequisite_id: uuid.UUID
) -> list[uuid.UUID] | None:
    """Would `lesson_id -> prerequisite_id` close a cycle? Return the cycle path if so.

    Edges are (lesson, its prerequisite). Breadth-first from the new prerequisite
    over existing edges (all kinds count); reaching `lesson_id` means a cycle.
    """
    if lesson_id == prerequisite_id:
        return [lesson_id, lesson_id]
    graph: dict[uuid.UUID, list[uuid.UUID]] = {}
    for source, target in edges:
        graph.setdefault(source, []).append(target)
    parent: dict[uuid.UUID, uuid.UUID | None] = {prerequisite_id: None}
    queue = deque([prerequisite_id])
    while queue:
        node = queue.popleft()
        if node == lesson_id:
            path: list[uuid.UUID] = []
            cursor: uuid.UUID | None = node
            while cursor is not None:
                path.append(cursor)
                cursor = parent[cursor]
            return [lesson_id, *reversed(path)]
        for nxt in graph.get(node, []):
            if nxt not in parent:
                parent[nxt] = node
                queue.append(nxt)
    return None


async def add_prerequisite(
    session: AsyncSession,
    actor: uuid.UUID,
    lesson_id: uuid.UUID,
    prerequisite_lesson_id: uuid.UUID,
    kind: str,
) -> LessonPrerequisite:
    lesson = await _get(session, Lesson, lesson_id)
    prerequisite = await _get(session, Lesson, prerequisite_lesson_id)
    if kind not in {k.value for k in PrerequisiteKind}:
        raise unprocessable("invalid_kind", "نوع المتطلب غير معروف.")
    if lesson.curriculum_version_id != prerequisite.curriculum_version_id:
        raise unprocessable(
            "cross_version_prerequisite", "لا يمكن الربط بين دروس من نسختي منهج مختلفتين."
        )
    # The version lock serializes concurrent edge inserts in the same version.
    await lock_version_for_structure(session, lesson.curriculum_version_id)
    edges = [
        (row.lesson_id, row.prerequisite_lesson_id)
        for row in (
            await session.execute(
                select(LessonPrerequisite).where(
                    LessonPrerequisite.curriculum_version_id == lesson.curriculum_version_id
                )
            )
        ).scalars()
    ]
    path = find_cycle_path(edges, lesson_id, prerequisite_lesson_id)
    if path is not None:
        raise Conflict(
            "prerequisite_cycle",
            "هذا الربط يصنع حلقة بين المتطلبات السابقة.",
            details={"path": [str(node) for node in path]},
        )
    row = LessonPrerequisite(
        lesson_id=lesson_id,
        prerequisite_lesson_id=prerequisite_lesson_id,
        kind=kind,
        curriculum_version_id=lesson.curriculum_version_id,
    )
    session.add(row)
    await save(session)
    await _audit(
        session,
        actor,
        "lesson_prerequisite.create",
        "lesson_prerequisite",
        row.id,
        {"lesson_id": lesson_id, "prerequisite_lesson_id": prerequisite_lesson_id, "kind": kind},
    )
    return row


async def remove_prerequisite(
    session: AsyncSession, actor: uuid.UUID, prerequisite_id: uuid.UUID
) -> None:
    row = await _get(session, LessonPrerequisite, prerequisite_id)
    await lock_version_for_structure(session, row.curriculum_version_id)
    await session.delete(row)
    await _audit(
        session, actor, "lesson_prerequisite.delete", "lesson_prerequisite", prerequisite_id
    )
