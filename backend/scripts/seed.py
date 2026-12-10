"""Controlled seed: one approved + published historical-event lesson.

Idempotent. Since 002 it writes the approved academic model (country ->
curriculum -> active version -> offering -> offering term -> offering subject ->
unit -> lesson) and marks the year current (T030). Lesson *content* still has no
admin UI (V4), so this remains the demo content path. Seeded content is marked with
`approved_by="seed:demo"` and must be replaced by curriculum-owner approved
content before any real classroom use.
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import date, datetime

from app.core.base import utcnow
from app.core.db import Database
from app.core.settings import Settings
from app.models_registry import (
    AcademicOffering,
    AcademicYear,
    Country,
    Curriculum,
    CurriculumVersion,
    Enrollment,
    EnrollmentHistory,
    Grade,
    Lesson,
    LessonVersion,
    OfferingSubject,
    OfferingTerm,
    SourceDocument,
    Student,
    Subject,
    Unit,
)
from app.modules.admin.models import SYSTEM_ACTOR_ID
from sqlalchemy import select

DEMO_EMAIL = "student@example.com"

LESSON_TITLE = "حرب أكتوبر 1973"
LESSON_SLUG = "october-1973"

LESSON_CONTENT = """في السادس من أكتوبر عام 1973 عبرت القوات المصرية قناة السويس واقتحمت خط بارليف على الضفة الشرقية، بينما فتحت سوريا جبهة قتال في مرتفعات الجولان في اليوم نفسه. استخدمت القوات المصرية المضخات المائية لإزالة السواتر الترابية، وأنشأت معابر على القناة لنقل القوات والمعدات إلى سيناء. حقق الهجوم المفاجئ تقدمًا سريعًا في الأيام الأولى، ثم توقف القتال تدريجيًا مع وصول قرارات مجلس الأمن. أصدر مجلس الأمن القرار 338 في الثاني والعشرين من أكتوبر عام 1973، ودعا إلى وقف إطلاق النار والتفاوض، ثم صدر القرار 339 لتثبيت وقف النار. عُقدت بعد ذلك اتفاقيات فض الاشتباك في سيناء عام 1974 وفي عام 1975، ثم وُقّع اتفاق كامب ديفيد عام 1978، وأعقبه معاهدة السلام المصرية الإسرائيلية عام 1979 التي نصت على انسحاب إسرائيل من سيناء. أدت الحرب إلى تغيير موازين القوى في المنطقة، وأعادت فتح طريق التسوية السياسية، وأصبح السادس من أكتوبر عيدًا قوميًا في مصر."""


CURRICULUM_NAME = "منهج وزارة التربية والتعليم"
VERSION_LABEL = "2026/2027"
SUBJECT_LABEL = "الدراسات الاجتماعية"
TERM_LABEL = "الفصل الدراسي الأول"
UNIT_TITLE = "الوحدة الأولى"


async def _one(session, statement):
    return (await session.execute(statement)).scalar_one_or_none()


async def _structure(db: Database) -> dict:
    """Year, grade and the full approved-model path down to the unit."""
    async with db.transaction() as session:
        year = await _one(session, select(AcademicYear).where(AcademicYear.label == "2026/2027"))
        if year is None:
            for other in (
                await session.execute(select(AcademicYear).where(AcademicYear.is_current))
            ).scalars():
                other.is_current = False
            await session.flush()
            year = AcademicYear(
                label="2026/2027",
                starts_on=date(2026, 9, 1),
                ends_on=date(2027, 6, 30),
                is_current=True,
            )
            session.add(year)
        grade = await _one(session, select(Grade).where(Grade.label == "الصف الثالث الإعدادي"))
        if grade is None:
            grade = Grade(label="الصف الثالث الإعدادي", stage="preparatory", sort_order=9)
            session.add(grade)
        country = await _one(session, select(Country).where(Country.code == "EG"))
        if country is None:
            country = Country(code="EG", name_ar="مصر")
            session.add(country)
        await session.flush()

        curriculum = await _one(
            session,
            select(Curriculum).where(
                Curriculum.country_id == country.id, Curriculum.name_ar == CURRICULUM_NAME
            ),
        )
        if curriculum is None:
            curriculum = Curriculum(country_id=country.id, name_ar=CURRICULUM_NAME)
            session.add(curriculum)
            await session.flush()
        version = await _one(
            session,
            select(CurriculumVersion).where(
                CurriculumVersion.curriculum_id == curriculum.id,
                CurriculumVersion.version_label == VERSION_LABEL,
            ),
        )
        if version is None:
            version = CurriculumVersion(
                curriculum_id=curriculum.id,
                version_label=VERSION_LABEL,
                status="active",
                activated_at=utcnow(),
            )
            session.add(version)
            await session.flush()
        offering = await _one(
            session,
            select(AcademicOffering).where(
                AcademicOffering.academic_year_id == year.id,
                AcademicOffering.grade_id == grade.id,
                AcademicOffering.curriculum_version_id == version.id,
            ),
        )
        if offering is None:
            offering = AcademicOffering(
                academic_year_id=year.id, grade_id=grade.id, curriculum_version_id=version.id
            )
            session.add(offering)
            await session.flush()
        term = await _one(
            session,
            select(OfferingTerm)
            .where(OfferingTerm.offering_id == offering.id)
            .order_by(OfferingTerm.sequence)
            .limit(1),
        )
        if term is None:
            term = OfferingTerm(
                offering_id=offering.id,
                label_ar=TERM_LABEL,
                sequence=1,
                starts_on=date(2026, 9, 1),
                ends_on=date(2027, 1, 31),
            )
            session.add(term)
            await session.flush()
        subject = await _one(session, select(Subject).where(Subject.label == SUBJECT_LABEL).limit(1))
        if subject is None:
            subject = Subject(label=SUBJECT_LABEL, code="social-studies")
            session.add(subject)
            await session.flush()
        link = await _one(
            session,
            select(OfferingSubject).where(
                OfferingSubject.offering_term_id == term.id,
                OfferingSubject.subject_id == subject.id,
            ),
        )
        if link is None:
            link = OfferingSubject(offering_term_id=term.id, subject_id=subject.id, sequence=1)
            session.add(link)
            await session.flush()
        unit = await _one(
            session,
            select(Unit).where(Unit.offering_subject_id == link.id).order_by(Unit.sequence).limit(1),
        )
        if unit is None:
            unit = Unit(offering_subject_id=link.id, title_ar=UNIT_TITLE, sequence=1)
            session.add(unit)
            await session.flush()
        return {
            "year": year, "grade": grade, "version": version, "offering": offering,
            "term": term, "unit": unit,
        }


async def _seed_lesson(db: Database, unit: Unit, version: CurriculumVersion) -> Lesson:
    async with db.transaction() as session:
        lesson = await _one(
            session,
            select(Lesson).where(
                Lesson.curriculum_version_id == version.id, Lesson.slug == LESSON_SLUG
            ),
        )
        document = await _one(
            session, select(SourceDocument).where(SourceDocument.title == "المصدر المعتمد: حرب أكتوبر")
        )
        if document is None:
            document = SourceDocument(
                title="المصدر المعتمد: حرب أكتوبر",
                storage_path=None,
                status="approved",
                approved_by="seed:demo",
                approved_at=utcnow(),
            )
            session.add(document)
            await session.flush()

        if lesson is None:
            lesson = Lesson(
                unit_id=unit.id,
                curriculum_version_id=version.id,
                sequence=1,
                slug=LESSON_SLUG,
                title=LESSON_TITLE,
            )
            session.add(lesson)
            await session.flush()

        published = await _one(
            session,
            select(LessonVersion).where(
                LessonVersion.lesson_id == lesson.id, LessonVersion.version_number == 1
            ),
        )
        if published is None:
            now = utcnow()
            session.add(
                LessonVersion(
                    lesson_id=lesson.id,
                    version_number=1,
                    status="published",
                    content=LESSON_CONTENT,
                    source_document_id=document.id,
                    approved_by="seed:demo",
                    approved_at=now,
                    published_at=now,
                )
            )
        return lesson


async def _seed_student(db: Database, structure: dict) -> None:
    student_id = uuid.uuid5(uuid.NAMESPACE_URL, f"edu-saas:{DEMO_EMAIL.lower()}")
    async with db.transaction() as session:
        student = await session.get(Student, student_id)
        if student is None:
            session.add(
                Student(
                    id=student_id, email=DEMO_EMAIL, display_name="طالب تجريبي", status="active"
                )
            )
            await session.flush()

        enrollment = await _one(
            session,
            select(Enrollment).where(
                Enrollment.student_id == student_id,
                Enrollment.academic_year_id == structure["year"].id,
                Enrollment.status.in_(("active", "suspended")),
            ),
        )
        if enrollment is None:
            enrollment = Enrollment(
                student_id=student_id,
                academic_year_id=structure["year"].id,
                offering_id=structure["offering"].id,
                active_offering_term_id=structure["term"].id,
                status="active",
            )
            session.add(enrollment)
            await session.flush()
            session.add(
                EnrollmentHistory(
                    enrollment_id=enrollment.id,
                    action="created",
                    to_status="active",
                    to_offering_term_id=structure["term"].id,
                    actor_user_id=SYSTEM_ACTOR_ID,
                    reason="seed:demo",
                )
            )


async def seed() -> dict:
    settings = Settings()
    db = Database(settings)
    try:
        structure = await _structure(db)
        lesson = await _seed_lesson(db, structure["unit"], structure["version"])
        await _seed_student(db, structure)
        return {
            "academic_year": structure["year"].label,
            "grade": structure["grade"].label,
            "lesson": lesson.title,
            "demo_email": DEMO_EMAIL,
            "seeded_at": datetime.now().isoformat(timespec="seconds"),
        }
    finally:
        await db.dispose()


if __name__ == "__main__":
    print(asyncio.run(seed()))
