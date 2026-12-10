"""Admin + student endpoint timings on a large structure (002 T053, SC-009).

Builds 5 curricula / 50 offerings / 2,000 lessons in a throwaway SQLite file
(in-process ASGI, no network), then times the admin tree, list and search
endpoints and the 001 student endpoints. Writes docs/performance_admin.json.

    uv run python -m scripts.measure_admin_performance
"""

from __future__ import annotations

import asyncio
import json
import statistics
import tempfile
import time
import uuid
from datetime import date
from pathlib import Path

import httpx
from app.core.db import Database
from app.core.security import create_dev_token
from app.core.settings import Settings
from app.main import create_app
from app.models_registry import (
    AcademicOffering,
    AcademicYear,
    Base,
    Country,
    Curriculum,
    CurriculumVersion,
    Enrollment,
    Grade,
    Lesson,
    LessonVersion,
    OfferingSubject,
    OfferingTerm,
    Student,
    Subject,
    Unit,
)
from app.modules.admin.service import bootstrap_first_admin
from app.modules.tutor.provider import build_provider

OUT = Path(__file__).resolve().parents[2] / "docs" / "performance_admin.json"
# 5 curricula x 10 offerings x 1 term x 1 subject x 2 units x 20 lessons = 2,000 lessons.
CURRICULA, OFFERINGS_PER_VERSION, UNITS_PER_SUBJECT, LESSONS_PER_UNIT = 5, 10, 2, 20


def dev_id(email: str) -> uuid.UUID:
    return uuid.uuid5(uuid.NAMESPACE_URL, f"edu-saas:{email}")


async def build(db: Database) -> dict:
    async with db.engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    ids: dict = {}
    async with db.transaction() as s:
        year = AcademicYear(
            label="2026/2027",
            starts_on=date(2026, 9, 1),
            ends_on=date(2027, 6, 30),
            is_current=True,
        )
        country = Country(code="EG", name_ar="مصر")
        subject = Subject(label="الدراسات الاجتماعية", code="social")
        grades = [
            Grade(label=f"صف {i}", stage="preparatory", sort_order=i)
            for i in range(OFFERINGS_PER_VERSION)
        ]
        s.add_all([year, country, subject, *grades])
        await s.flush()
        lessons = 0
        for c in range(CURRICULA):
            curriculum = Curriculum(country_id=country.id, name_ar=f"منهج {c}")
            s.add(curriculum)
            await s.flush()
            version = CurriculumVersion(
                curriculum_id=curriculum.id, version_label="v1", status="active"
            )
            s.add(version)
            await s.flush()
            ids.setdefault("version", version.id)
            for g, grade in enumerate(grades):
                offering = AcademicOffering(
                    academic_year_id=year.id, grade_id=grade.id, curriculum_version_id=version.id
                )
                s.add(offering)
                await s.flush()
                term = OfferingTerm(
                    offering_id=offering.id,
                    label_ar="الأول",
                    sequence=1,
                    starts_on=date(2026, 9, 1),
                    ends_on=date(2027, 1, 31),
                )
                s.add(term)
                await s.flush()
                link = OfferingSubject(offering_term_id=term.id, subject_id=subject.id, sequence=1)
                s.add(link)
                await s.flush()
                for u in range(UNITS_PER_SUBJECT):
                    unit = Unit(offering_subject_id=link.id, title_ar=f"وحدة {u}", sequence=u + 1)
                    s.add(unit)
                    await s.flush()
                    for n in range(LESSONS_PER_UNIT):
                        lesson = Lesson(
                            unit_id=unit.id,
                            curriculum_version_id=version.id,
                            sequence=n + 1,
                            slug=f"l-{g}-{u}-{n}",
                            title=f"درس {n}",
                        )
                        s.add(lesson)
                        await s.flush()
                        s.add(
                            LessonVersion(
                                lesson_id=lesson.id,
                                version_number=1,
                                status="published",
                                content="نص",
                            )
                        )
                        lessons += 1
                if c == 0 and g == 0:
                    ids["offering"], ids["term"] = offering.id, term.id
        student = Student(
            id=dev_id("student@example.com"), email="student@example.com", status="active"
        )
        s.add(student)
        await s.flush()
        s.add(
            Enrollment(
                student_id=student.id,
                academic_year_id=year.id,
                offering_id=ids["offering"],
                active_offering_term_id=ids["term"],
                status="active",
            )
        )
        await bootstrap_first_admin(
            s, user_id=dev_id("admin@example.com"), email="admin@example.com"
        )
    ids["lessons"] = lessons
    return ids


async def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        settings = Settings(
            _env_file=None,
            app_env="dev",
            auth_mode="dev",  # type: ignore[call-arg]
            database_url=f"sqlite+aiosqlite:///{tmp}/perf.db",
            ai_provider="mock",
            dev_jwt_secret="perf-secret",
        )
        db = Database(settings)
        ids = await build(db)
        app = create_app(settings)
        app.state.db, app.state.provider = db, build_provider(settings)
        admin = {
            "Authorization": "Bearer "
            + create_dev_token(
                subject=dev_id("admin@example.com"), email="admin@example.com", settings=settings
            )
        }
        student = {
            "Authorization": "Bearer "
            + create_dev_token(
                subject=dev_id("student@example.com"),
                email="student@example.com",
                settings=settings,
            )
        }
        targets = {
            "admin_tree (1 version, 10 offerings, 400 lessons)": (
                "GET",
                f"/api/v1/admin/curriculum-versions/{ids['version']}/tree",
                admin,
            ),
            "admin_curricula_list": ("GET", "/api/v1/admin/curricula", admin),
            "admin_student_search": ("GET", "/api/v1/admin/students?q=student", admin),
            "admin_audit_log": ("GET", "/api/v1/admin/audit-log", admin),
            "student_context": ("GET", "/api/v1/me/context", student),
            "student_lessons (40 in the term)": ("GET", "/api/v1/lessons", student),
        }
        results = {}
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://perf") as client:
            for name, (method, path, headers) in targets.items():
                samples = []
                for _ in range(15):
                    start = time.perf_counter()
                    response = await client.request(method, path, headers=headers)
                    samples.append((time.perf_counter() - start) * 1000)
                    response.raise_for_status()
                samples.sort()
                results[name] = {
                    "p50_ms": round(statistics.median(samples), 1),
                    "p95_ms": round(samples[int(0.95 * (len(samples) - 1))], 1),
                }
        await db.dispose()
    report = {
        "environment": "in-process ASGI, SQLite temp file, WSL2 drvfs",
        "data": {
            "curricula": CURRICULA,
            "offerings": CURRICULA * OFFERINGS_PER_VERSION,
            "lessons": ids["lessons"],
        },
        "results": results,
    }
    OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
