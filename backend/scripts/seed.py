"""Controlled seed: one approved + published historical-event lesson.

Idempotent. This is the MVP's *only* content path; the admin approval UI is
out of scope for this feature (research R-8). Seeded content is marked with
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
    AcademicYear,
    CurriculumVersion,
    Enrollment,
    Grade,
    Lesson,
    LessonVersion,
    SourceDocument,
    Student,
    Subject,
    Term,
)
from sqlalchemy import select

DEMO_EMAIL = "student@example.com"

LESSON_TITLE = "حرب أكتوبر 1973"
LESSON_SLUG = "october-1973"

LESSON_CONTENT = """في السادس من أكتوبر عام 1973 عبرت القوات المصرية قناة السويس واقتحمت خط بارليف على الضفة الشرقية، بينما فتحت سوريا جبهة قتال في مرتفعات الجولان في اليوم نفسه. استخدمت القوات المصرية المضخات المائية لإزالة السواتر الترابية، وأنشأت معابر على القناة لنقل القوات والمعدات إلى سيناء. حقق الهجوم المفاجئ تقدمًا سريعًا في الأيام الأولى، ثم توقف القتال تدريجيًا مع وصول قرارات مجلس الأمن. أصدر مجلس الأمن القرار 338 في الثاني والعشرين من أكتوبر عام 1973، ودعا إلى وقف إطلاق النار والتفاوض، ثم صدر القرار 339 لتثبيت وقف النار. عُقدت بعد ذلك اتفاقيات فض الاشتباك في سيناء عام 1974 وفي عام 1975، ثم وُقّع اتفاق كامب ديفيد عام 1978، وأعقبه معاهدة السلام المصرية الإسرائيلية عام 1979 التي نصت على انسحاب إسرائيل من سيناء. أدت الحرب إلى تغيير موازين القوى في المنطقة، وأعادت فتح طريق التسوية السياسية، وأصبح السادس من أكتوبر عيدًا قوميًا في مصر."""


async def _get_or_create_year(db: Database) -> AcademicYear:
    async with db.transaction() as session:
        year = (
            await session.execute(
                select(AcademicYear).where(AcademicYear.label == "2026/2027")
            )
        ).scalar_one_or_none()
        if year is None:
            year = AcademicYear(
                label="2026/2027",
                starts_on=date(2026, 9, 1),
                ends_on=date(2027, 6, 30),
                is_current=True,
            )
            session.add(year)
            await session.flush()
        else:
            year.is_current = True
        return year


async def _get_or_create_grade(db: Database) -> Grade:
    async with db.transaction() as session:
        grade = (
            await session.execute(select(Grade).where(Grade.label == "الصف الثالث الإعدادي"))
        ).scalar_one_or_none()
        if grade is None:
            grade = Grade(label="الصف الثالث الإعدادي", stage="preparatory", sort_order=9)
            session.add(grade)
            await session.flush()
        return grade


async def _get_or_create_term(db: Database, year: AcademicYear, grade: Grade) -> Term:
    async with db.transaction() as session:
        term = (
            await session.execute(
                select(Term).where(
                    Term.academic_year_id == year.id,
                    Term.grade_id == grade.id,
                    Term.label == "الفصل الدراسي الأول",
                )
            )
        ).scalar_one_or_none()
        if term is None:
            term = Term(
                academic_year_id=year.id,
                grade_id=grade.id,
                label="الفصل الدراسي الأول",
                starts_on=date(2026, 9, 1),
                ends_on=date(2027, 1, 31),
            )
            session.add(term)
            await session.flush()
        return term


async def _get_or_create_subject(db: Database, year: AcademicYear, grade: Grade) -> Subject:
    async with db.transaction() as session:
        version = (
            await session.execute(
                select(CurriculumVersion).where(
                    CurriculumVersion.academic_year_id == year.id,
                    CurriculumVersion.curriculum_name == "منهج وزارة التربية والتعليم",
                )
            )
        ).scalar_one_or_none()
        if version is None:
            version = CurriculumVersion(
                country="EG",
                curriculum_name="منهج وزارة التربية والتعليم",
                version_label="2026/2027",
                academic_year_id=year.id,
            )
            session.add(version)
            await session.flush()

        subject = (
            await session.execute(
                select(Subject).where(
                    Subject.grade_id == grade.id,
                    Subject.curriculum_version_id == version.id,
                    Subject.label == "الدراسات الاجتماعية",
                )
            )
        ).scalar_one_or_none()
        if subject is None:
            subject = Subject(
                grade_id=grade.id,
                curriculum_version_id=version.id,
                label="الدراسات الاجتماعية",
            )
            session.add(subject)
            await session.flush()
        return subject


async def _seed_lesson(db: Database, subject: Subject) -> Lesson:
    async with db.transaction() as session:
        lesson = (
            await session.execute(select(Lesson).where(Lesson.slug == LESSON_SLUG))
        ).scalar_one_or_none()

        document = (
            await session.execute(
                select(SourceDocument).where(SourceDocument.title == "المصدر المعتمد: حرب أكتوبر")
            )
        ).scalar_one_or_none()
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
                subject_id=subject.id, slug=LESSON_SLUG, title=LESSON_TITLE
            )
            session.add(lesson)
            await session.flush()

        published = (
            await session.execute(
                select(LessonVersion).where(
                    LessonVersion.lesson_id == lesson.id,
                    LessonVersion.version_number == 1,
                )
            )
        ).scalar_one_or_none()
        if published is None:
            now = utcnow()
            published = LessonVersion(
                lesson_id=lesson.id,
                version_number=1,
                status="published",
                content=LESSON_CONTENT,
                source_document_id=document.id,
                approved_by="seed:demo",
                approved_at=now,
                published_at=now,
            )
            session.add(published)
            await session.flush()
        return lesson


async def _seed_student(db: Database, year: AcademicYear, grade: Grade, term: Term) -> None:
    student_id = uuid.uuid5(uuid.NAMESPACE_URL, f"edu-saas:{DEMO_EMAIL.lower()}")
    async with db.transaction() as session:
        student = await session.get(Student, student_id)
        if student is None:
            student = Student(
                id=student_id,
                email=DEMO_EMAIL,
                display_name="طالب تجريبي",
                status="active",
            )
            session.add(student)
            await session.flush()

        enrollment = (
            await session.execute(
                select(Enrollment).where(
                    Enrollment.student_id == student_id,
                    Enrollment.academic_year_id == year.id,
                )
            )
        ).scalar_one_or_none()
        if enrollment is None:
            session.add(
                Enrollment(
                    student_id=student_id,
                    academic_year_id=year.id,
                    grade_id=grade.id,
                    term_id=term.id,
                    status="active",
                )
            )


async def seed() -> dict:
    settings = Settings()
    db = Database(settings)
    try:
        year = await _get_or_create_year(db)
        grade = await _get_or_create_grade(db)
        term = await _get_or_create_term(db, year, grade)
        subject = await _get_or_create_subject(db, year, grade)
        lesson = await _seed_lesson(db, subject)
        await _seed_student(db, year, grade, term)
        return {
            "academic_year": year.label,
            "grade": grade.label,
            "lesson": lesson.title,
            "demo_email": DEMO_EMAIL,
            "seeded_at": datetime.now().isoformat(timespec="seconds"),
        }
    finally:
        await db.dispose()


if __name__ == "__main__":
    print(asyncio.run(seed()))
