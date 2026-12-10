"""002 backfill: map the 001 demo data onto the approved academic model.

Implements exactly the mapping table in specs/002-academic-administration/
research.md R-2 (T025). Idempotent: rows that already exist are reused.
Aborts with a clear error if an academic year has more than one curriculum
version (the demo cannot tell which one an enrollment meant).

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-10
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SYSTEM_ACTOR_ID = uuid.UUID("00000000-0000-0000-0000-000000000000")
DEFAULT_UNIT_TITLE = "الوحدة الأولى"
COUNTRY_NAMES = {"EG": "مصر"}


def _type(column: str) -> sa.types.TypeEngine | None:
    """Typed columns so UUIDs and dates bind the same way the ORM stores them."""
    if column == "id" or column.endswith("_id"):
        return sa.Uuid()
    if column in {"created_at", "updated_at", "activated_at"}:
        return sa.DateTime(timezone=True)
    if column in {"starts_on", "ends_on"}:
        return sa.Date()
    return None


def _t(name: str, *columns: str) -> sa.Table:
    return sa.table(name, *(sa.column(c, _type(c)) for c in columns))


academic_years = _t("academic_years", "id", "label", "starts_on", "is_current")
terms = _t("terms", "id", "academic_year_id", "grade_id", "label", "starts_on", "ends_on")
countries = _t("countries", "id", "code", "name_ar", "is_archived", "created_at", "updated_at")
curricula = _t(
    "curricula", "id", "country_id", "name_ar", "is_archived", "created_at", "updated_at"
)
versions = _t(
    "curriculum_versions",
    "id",
    "country",
    "curriculum_name",
    "academic_year_id",
    "curriculum_id",
    "status",
    "activated_at",
)
offerings = _t(
    "academic_offerings",
    "id",
    "academic_year_id",
    "grade_id",
    "curriculum_version_id",
    "is_archived",
    "created_at",
    "updated_at",
)
offering_terms = _t(
    "offering_terms",
    "id",
    "offering_id",
    "label_ar",
    "sequence",
    "starts_on",
    "ends_on",
    "legacy_term_id",
    "created_at",
    "updated_at",
)
subjects = _t("subjects", "id", "grade_id", "curriculum_version_id", "label")
offering_subjects = _t(
    "offering_subjects",
    "id",
    "offering_term_id",
    "subject_id",
    "sequence",
    "created_at",
    "updated_at",
)
units = _t("units", "id", "offering_subject_id", "title_ar", "sequence", "created_at", "updated_at")
lessons = _t("lessons", "id", "subject_id", "title", "unit_id", "curriculum_version_id", "sequence")
enrollments = _t(
    "enrollments",
    "id",
    "academic_year_id",
    "grade_id",
    "term_id",
    "status",
    "offering_id",
    "active_offering_term_id",
)
history = _t(
    "enrollment_history",
    "id",
    "enrollment_id",
    "action",
    "to_status",
    "to_offering_term_id",
    "actor_user_id",
    "reason",
    "created_at",
    "updated_at",
)


def _now() -> datetime:
    return datetime.now(UTC)


def upgrade() -> None:
    bind = op.get_bind()
    now = _now()
    stamps = {"created_at": now, "updated_at": now}

    # 0. Guard: one curriculum version per academic year (R-2).
    per_year: dict = defaultdict(list)
    for row in bind.execute(sa.select(versions.c.id, versions.c.academic_year_id)):
        per_year[row.academic_year_id].append(row.id)
    crowded = {year: ids for year, ids in per_year.items() if len(ids) > 1}
    if crowded:
        raise RuntimeError(
            "0005 backfill aborted: these academic years have more than one curriculum "
            f"version, so enrollments cannot be mapped safely: {sorted(map(str, crowded))}"
        )

    # 0b. At most one current academic year: keep the latest starts_on.
    current = list(
        bind.execute(
            sa.select(academic_years.c.id, academic_years.c.label)
            .where(academic_years.c.is_current.is_(True))
            .order_by(academic_years.c.starts_on.desc())
        )
    )
    if len(current) > 1:
        cleared = [row.id for row in current[1:]]
        print(f"0005: kept current year {current[0].label}; cleared {len(cleared)} other(s)")
        bind.execute(
            academic_years.update().where(academic_years.c.id.in_(cleared)).values(is_current=False)
        )

    # 1. countries + curricula from the demo strings.
    country_ids: dict[str, uuid.UUID] = {
        r.code: r.id for r in bind.execute(sa.select(countries.c.id, countries.c.code))
    }
    curriculum_ids: dict[tuple, uuid.UUID] = {
        (r.country_id, r.name_ar): r.id
        for r in bind.execute(
            sa.select(curricula.c.id, curricula.c.country_id, curricula.c.name_ar)
        )
    }
    version_rows = list(
        bind.execute(
            sa.select(
                versions.c.id,
                versions.c.country,
                versions.c.curriculum_name,
                versions.c.academic_year_id,
                versions.c.curriculum_id,
            )
        )
    )
    for row in version_rows:
        code = row.country or "EG"
        if code not in country_ids:
            country_ids[code] = uuid.uuid4()
            bind.execute(
                countries.insert().values(
                    id=country_ids[code],
                    code=code,
                    name_ar=COUNTRY_NAMES.get(code, code),
                    is_archived=False,
                    **stamps,
                )
            )
        key = (country_ids[code], row.curriculum_name)
        if key not in curriculum_ids:
            curriculum_ids[key] = uuid.uuid4()
            bind.execute(
                curricula.insert().values(
                    id=curriculum_ids[key],
                    country_id=key[0],
                    name_ar=row.curriculum_name,
                    is_archived=False,
                    **stamps,
                )
            )
        if row.curriculum_id is None:
            bind.execute(
                versions.update()
                .where(versions.c.id == row.id)
                .values(curriculum_id=curriculum_ids[key], status="active", activated_at=now)
            )
    version_of_year = {row.academic_year_id: row.id for row in version_rows}

    # 2. offerings for (year, grade, version) with subjects or enrollments.
    wanted: set[tuple] = set()
    for s in bind.execute(sa.select(subjects.c.grade_id, subjects.c.curriculum_version_id)):
        year = next((y for y, v in version_of_year.items() if v == s.curriculum_version_id), None)
        if year is not None and s.grade_id is not None:
            wanted.add((year, s.grade_id, s.curriculum_version_id))
    enrollment_rows = list(
        bind.execute(
            sa.select(
                enrollments.c.id,
                enrollments.c.academic_year_id,
                enrollments.c.grade_id,
                enrollments.c.term_id,
                enrollments.c.status,
                enrollments.c.offering_id,
            )
        )
    )
    for e in enrollment_rows:
        version_id = version_of_year.get(e.academic_year_id)
        if version_id is None:
            raise RuntimeError(
                f"0005 backfill aborted: enrollment {e.id} has no curriculum version "
                "for its academic year"
            )
        wanted.add((e.academic_year_id, e.grade_id, version_id))
    offering_ids: dict[tuple, uuid.UUID] = {
        (r.academic_year_id, r.grade_id, r.curriculum_version_id): r.id
        for r in bind.execute(
            sa.select(
                offerings.c.id,
                offerings.c.academic_year_id,
                offerings.c.grade_id,
                offerings.c.curriculum_version_id,
            )
        )
    }
    for key in sorted(wanted, key=str):
        if key not in offering_ids:
            offering_ids[key] = uuid.uuid4()
            bind.execute(
                offerings.insert().values(
                    id=offering_ids[key],
                    academic_year_id=key[0],
                    grade_id=key[1],
                    curriculum_version_id=key[2],
                    is_archived=False,
                    **stamps,
                )
            )

    # 3. offering_terms from legacy terms (same dates/label, sequence by starts_on).
    term_of_legacy: dict[uuid.UUID, uuid.UUID] = {
        r.legacy_term_id: r.id
        for r in bind.execute(sa.select(offering_terms.c.id, offering_terms.c.legacy_term_id))
        if r.legacy_term_id is not None
    }
    terms_by_offering: dict[uuid.UUID, list[uuid.UUID]] = defaultdict(list)
    for (year, grade, _version_id), offering_id in offering_ids.items():
        legacy = list(
            bind.execute(
                sa.select(terms)
                .where(terms.c.academic_year_id == year, terms.c.grade_id == grade)
                .order_by(terms.c.starts_on)
            )
        )
        for sequence, term in enumerate(legacy, start=1):
            if term.id not in term_of_legacy:
                term_of_legacy[term.id] = uuid.uuid4()
                bind.execute(
                    offering_terms.insert().values(
                        id=term_of_legacy[term.id],
                        offering_id=offering_id,
                        label_ar=term.label,
                        sequence=sequence,
                        starts_on=term.starts_on,
                        ends_on=term.ends_on,
                        legacy_term_id=term.id,
                        **stamps,
                    )
                )
            terms_by_offering[offering_id].append(term_of_legacy[term.id])

    # 4. offering_subjects (every term of the subject's offering) + default unit.
    existing_links = {
        (r.offering_term_id, r.subject_id): r.id
        for r in bind.execute(
            sa.select(
                offering_subjects.c.id,
                offering_subjects.c.offering_term_id,
                offering_subjects.c.subject_id,
            )
        )
    }
    existing_units = {
        r.offering_subject_id: r.id
        for r in bind.execute(
            sa.select(units.c.id, units.c.offering_subject_id).where(units.c.sequence == 1)
        )
    }
    first_unit_of_subject: dict[uuid.UUID, uuid.UUID] = {}
    subject_rows = list(
        bind.execute(
            sa.select(
                subjects.c.id, subjects.c.grade_id, subjects.c.curriculum_version_id
            ).order_by(subjects.c.label)
        )
    )
    for s in subject_rows:
        year = next((y for y, v in version_of_year.items() if v == s.curriculum_version_id), None)
        offering_id = offering_ids.get((year, s.grade_id, s.curriculum_version_id))
        if offering_id is None:
            continue
        for term_id in terms_by_offering[offering_id]:
            link = existing_links.get((term_id, s.id))
            if link is None:
                sequence = 1 + sum(1 for (t, _) in existing_links if t == term_id)
                link = uuid.uuid4()
                existing_links[(term_id, s.id)] = link
                bind.execute(
                    offering_subjects.insert().values(
                        id=link,
                        offering_term_id=term_id,
                        subject_id=s.id,
                        sequence=sequence,
                        **stamps,
                    )
                )
            unit_id = existing_units.get(link)
            if unit_id is None:
                unit_id = uuid.uuid4()
                existing_units[link] = unit_id
                bind.execute(
                    units.insert().values(
                        id=unit_id,
                        offering_subject_id=link,
                        title_ar=DEFAULT_UNIT_TITLE,
                        sequence=1,
                        **stamps,
                    )
                )
            # The *first* term's default unit hosts the subject's lessons.
            first_unit_of_subject.setdefault(s.id, unit_id)

    # 5. lessons: unit, version, sequence by title.
    counters: dict[uuid.UUID, int] = defaultdict(int)
    for lesson in bind.execute(
        sa.select(lessons.c.id, lessons.c.subject_id, lessons.c.unit_id, lessons.c.title).order_by(
            lessons.c.title
        )
    ):
        if lesson.unit_id is not None:
            continue
        unit_id = first_unit_of_subject.get(lesson.subject_id)
        if unit_id is None:
            raise RuntimeError(f"0005 backfill aborted: lesson {lesson.id} has no unit to join")
        version_id = next(
            s.curriculum_version_id for s in subject_rows if s.id == lesson.subject_id
        )
        counters[unit_id] += 1
        bind.execute(
            lessons.update()
            .where(lessons.c.id == lesson.id)
            .values(unit_id=unit_id, curriculum_version_id=version_id, sequence=counters[unit_id])
        )

    # 6. enrollments: offering + active term, one 'migrated' history row each.
    for e in enrollment_rows:
        if e.offering_id is not None:
            continue
        offering_id = offering_ids[
            (e.academic_year_id, e.grade_id, version_of_year[e.academic_year_id])
        ]
        term_id = term_of_legacy.get(e.term_id)
        if term_id is None:
            raise RuntimeError(f"0005 backfill aborted: enrollment {e.id} term was not mapped")
        bind.execute(
            enrollments.update()
            .where(enrollments.c.id == e.id)
            .values(offering_id=offering_id, active_offering_term_id=term_id)
        )
        bind.execute(
            history.insert().values(
                id=uuid.uuid4(),
                enrollment_id=e.id,
                action="migrated",
                to_status=e.status,
                to_offering_term_id=term_id,
                actor_user_id=SYSTEM_ACTOR_ID,
                reason="002 backfill (0005)",
                **stamps,
            )
        )


def downgrade() -> None:
    """Pre-production rollback only: removes the academic-model rows and links.

    Anything an admin built on the new model after 0005 is removed as well.
    """
    bind = op.get_bind()
    bind.execute(history.delete().where(history.c.action == "migrated"))
    bind.execute(enrollments.update().values(offering_id=None, active_offering_term_id=None))
    bind.execute(lessons.update().values(unit_id=None, curriculum_version_id=None, sequence=None))
    bind.execute(units.delete())
    bind.execute(offering_subjects.delete())
    bind.execute(offering_terms.delete())
    bind.execute(offerings.delete())
    bind.execute(versions.update().values(curriculum_id=None, status="draft", activated_at=None))
    bind.execute(curricula.delete())
    bind.execute(countries.delete())
