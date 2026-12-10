"""002 US2: admins build, activate, copy and archive curriculum versions (T040)."""

from __future__ import annotations

import uuid

import pytest
from app.modules.admin.service import bootstrap_first_admin

from tests.conftest import seed_world, token_for

ADMIN = "admin@example.com"
BASE = "/api/v1/admin"


@pytest.fixture
async def admin(database, settings) -> dict[str, str]:
    async with database.transaction() as session:
        await bootstrap_first_admin(
            session, user_id=uuid.uuid5(uuid.NAMESPACE_URL, f"edu-saas:{ADMIN}"), email=ADMIN
        )
    return {"Authorization": f"Bearer {token_for(ADMIN, settings)}"}


async def _ok(response, status: int = 201) -> dict:
    assert response.status_code == status, response.text
    return response.json() if response.content else {}


async def _build_draft(client, admin, seeded) -> dict:
    """Country/curriculum/version + offering, term, subject, unit, two lessons."""
    country = await _ok(
        await client.post(
            f"{BASE}/countries", headers=admin, json={"code": "SA", "name_ar": "السعودية"}
        )
    )
    curriculum = await _ok(
        await client.post(
            f"{BASE}/curricula",
            headers=admin,
            json={"country_id": country["id"], "name_ar": "منهج"},
        )
    )
    version = await _ok(
        await client.post(
            f"{BASE}/curricula/{curriculum['id']}/versions",
            headers=admin,
            json={"version_label": "v1"},
        )
    )
    assert version["status"] == "draft"
    offering = await _ok(
        await client.post(
            f"{BASE}/curriculum-versions/{version['id']}/offerings",
            headers=admin,
            json={"academic_year_id": str(seeded["year_id"]), "grade_id": str(seeded["grade_id"])},
        )
    )
    term = await _ok(
        await client.post(
            f"{BASE}/offerings/{offering['id']}/terms",
            headers=admin,
            json={
                "label_ar": "الأول",
                "sequence": 1,
                "starts_on": "2026-09-01",
                "ends_on": "2027-01-31",
            },
        )
    )
    link = await _ok(
        await client.post(
            f"{BASE}/offering-terms/{term['id']}/subjects",
            headers=admin,
            json={"subject_id": str(seeded["subject_id"]), "sequence": 1},
        )
    )
    unit = await _ok(
        await client.post(
            f"{BASE}/offering-subjects/{link['id']}/units",
            headers=admin,
            json={"title_ar": "الوحدة", "sequence": 1},
        )
    )
    first = await _ok(
        await client.post(
            f"{BASE}/units/{unit['id']}/lessons",
            headers=admin,
            json={"title": "درس 1", "slug": "lesson-1", "sequence": 1},
        )
    )
    second = await _ok(
        await client.post(
            f"{BASE}/units/{unit['id']}/lessons",
            headers=admin,
            json={"title": "درس 2", "slug": "lesson-2", "sequence": 2},
        )
    )
    return {
        "version": version,
        "offering": offering,
        "term": term,
        "link": link,
        "unit": unit,
        "lessons": [first, second],
        "curriculum": curriculum,
    }


@pytest.mark.asyncio
async def test_build_reorder_prerequisites_and_tree(client, database, admin) -> None:
    seeded = await seed_world(database)
    built = await _build_draft(client, admin, seeded)
    first, second = (lesson["id"] for lesson in built["lessons"])

    # Duplicate offering and duplicate slug inside the version are refused.
    dup = await client.post(
        f"{BASE}/curriculum-versions/{built['version']['id']}/offerings",
        headers=admin,
        json={"academic_year_id": str(seeded["year_id"]), "grade_id": str(seeded["grade_id"])},
    )
    assert dup.status_code == 409 and dup.json()["error"]["code"] == "duplicate"
    slug = await client.post(
        f"{BASE}/units/{built['unit']['id']}/lessons",
        headers=admin,
        json={"title": "x", "slug": "lesson-1", "sequence": 9},
    )
    assert slug.status_code == 409

    # Overlapping or out-of-year term dates are refused.
    overlap = await client.post(
        f"{BASE}/offerings/{built['offering']['id']}/terms",
        headers=admin,
        json={
            "label_ar": "متداخل",
            "sequence": 2,
            "starts_on": "2027-01-01",
            "ends_on": "2027-03-01",
        },
    )
    assert overlap.status_code == 422 and overlap.json()["error"]["code"] == "term_dates_invalid"
    outside = await client.post(
        f"{BASE}/offerings/{built['offering']['id']}/terms",
        headers=admin,
        json={
            "label_ar": "خارج",
            "sequence": 3,
            "starts_on": "2027-06-01",
            "ends_on": "2027-08-01",
        },
    )
    assert outside.status_code == 422

    # Atomic reorder.
    await _ok(
        await client.put(
            f"{BASE}/units/{built['unit']['id']}/lesson-order",
            headers=admin,
            json={"lesson_ids": [second, first]},
        ),
        204,
    )
    tree = await _ok(
        await client.get(
            f"{BASE}/curriculum-versions/{built['version']['id']}/tree", headers=admin
        ),
        200,
    )
    lessons = tree["offerings"][0]["terms"][0]["subjects"][0]["units"][0]["lessons"]
    assert [lesson["id"] for lesson in lessons] == [second, first]

    # Prerequisites: an edge, then the reverse edge is a cycle with a path.
    await _ok(
        await client.post(
            f"{BASE}/lessons/{second}/prerequisites",
            headers=admin,
            json={"prerequisite_lesson_id": first, "kind": "required"},
        )
    )
    cycle = await client.post(
        f"{BASE}/lessons/{first}/prerequisites",
        headers=admin,
        json={"prerequisite_lesson_id": second, "kind": "related"},
    )
    assert cycle.status_code == 409
    assert cycle.json()["error"]["code"] == "prerequisite_cycle"
    assert cycle.json()["error"]["details"]["path"][0] == first

    # Cross-version prerequisite is refused (seed lesson belongs to another version).
    cross = await client.post(
        f"{BASE}/lessons/{first}/prerequisites",
        headers=admin,
        json={"prerequisite_lesson_id": str(seeded["lesson_id"])},
    )
    assert cross.status_code == 422
    assert cross.json()["error"]["code"] == "cross_version_prerequisite"

    # Delete with dependants is refused.
    blocked = await client.delete(f"{BASE}/units/{built['unit']['id']}", headers=admin)
    assert blocked.status_code == 409 and blocked.json()["error"]["code"] == "has_dependants"


@pytest.mark.asyncio
async def test_lifecycle_copy_and_draft_only_structure(client, database, admin) -> None:
    seeded = await seed_world(database)
    built = await _build_draft(client, admin, seeded)
    version_id = built["version"]["id"]
    first, second = (lesson["id"] for lesson in built["lessons"])
    await _ok(
        await client.post(
            f"{BASE}/lessons/{second}/prerequisites",
            headers=admin,
            json={"prerequisite_lesson_id": first},
        )
    )

    activated = await _ok(
        await client.post(f"{BASE}/curriculum-versions/{version_id}/activate", headers=admin), 200
    )
    assert activated["status"] == "active"

    # Structure is frozen once active.
    frozen = await client.post(
        f"{BASE}/units/{built['unit']['id']}/lessons",
        headers=admin,
        json={"title": "جديد", "slug": "new", "sequence": 3},
    )
    assert frozen.status_code == 409 and frozen.json()["error"]["code"] == "version_not_draft"
    again = await client.post(f"{BASE}/curriculum-versions/{version_id}/activate", headers=admin)
    assert again.json()["error"]["code"] == "invalid_version_transition"

    # Deep copy: same shape, new ids, source untouched, prerequisite remapped.
    copy = await _ok(
        await client.post(
            f"{BASE}/curriculum-versions/{version_id}/copy",
            headers=admin,
            json={"version_label": "v2"},
        )
    )
    assert copy["status"] == "draft" and copy["copied_from_version_id"] == version_id
    source_tree = await _ok(
        await client.get(f"{BASE}/curriculum-versions/{version_id}/tree", headers=admin), 200
    )
    copy_tree = await _ok(
        await client.get(f"{BASE}/curriculum-versions/{copy['id']}/tree", headers=admin), 200
    )

    def shape(tree: dict) -> list:
        return [
            [
                [
                    [[lesson["slug"] for lesson in unit["lessons"]] for unit in subject["units"]]
                    for subject in term["subjects"]
                ]
                for term in offering["terms"]
            ]
            for offering in tree["offerings"]
        ]

    assert shape(copy_tree) == shape(source_tree)
    source_ids = {
        lesson["id"]
        for lesson in source_tree["offerings"][0]["terms"][0]["subjects"][0]["units"][0]["lessons"]
    }
    copy_ids = {
        lesson["id"]
        for lesson in copy_tree["offerings"][0]["terms"][0]["subjects"][0]["units"][0]["lessons"]
    }
    assert not source_ids & copy_ids
    assert len(copy_tree["prerequisites"]) == 1
    assert copy_tree["prerequisites"][0]["lesson_id"] in copy_ids
    assert source_tree["version"]["status"] == "active"

    # The seeded version has an open enrollment: archiving it is refused.
    blocked = await client.post(
        f"{BASE}/curriculum-versions/{seeded['curriculum_version_id']}/archive", headers=admin
    )
    assert blocked.status_code == 409 and blocked.json()["error"]["code"] == "has_dependants"
    archived = await _ok(
        await client.post(f"{BASE}/curriculum-versions/{version_id}/archive", headers=admin), 200
    )
    assert archived["status"] == "archived"


@pytest.mark.asyncio
async def test_reference_data_and_single_current_year(client, database, admin) -> None:
    await seed_world(database)
    year = await _ok(
        await client.post(
            f"{BASE}/academic-years",
            headers=admin,
            json={"label": "2027/2028", "starts_on": "2027-09-01", "ends_on": "2028-06-30"},
        )
    )
    assert year["is_current"] is False
    await _ok(
        await client.post(f"{BASE}/academic-years/{year['id']}/make-current", headers=admin), 200
    )
    years = (await client.get(f"{BASE}/academic-years", headers=admin)).json()["items"]
    assert [y["label"] for y in years if y["is_current"]] == ["2027/2028"]

    grade = await _ok(
        await client.post(
            f"{BASE}/grades", headers=admin, json={"label": "الصف الأول الإعدادي", "sort_order": 7}
        )
    )
    assert grade["stage"] == "preparatory"
    subject = await _ok(
        await client.post(
            f"{BASE}/subjects", headers=admin, json={"code": "math", "label": "الرياضيات"}
        )
    )
    dup = await client.post(
        f"{BASE}/subjects", headers=admin, json={"code": "math", "label": "رياضيات"}
    )
    assert dup.status_code == 409
    assert subject["code"] == "math"

    audit = (await client.get(f"{BASE}/audit-log", headers=admin)).json()["items"]
    actions = {row["action"] for row in audit}
    assert {
        "academic_year.create",
        "academic_year.make_current",
        "grade.create",
        "subject.create",
    } <= actions


@pytest.mark.asyncio
async def test_admin_lists_support_q_limit_cursor(client, database, admin) -> None:
    """contracts/api.md Admin conventions (002 T064)."""
    await seed_world(database)
    for code, name in (("SA", "السعودية"), ("AE", "الإمارات"), ("JO", "الأردن")):
        await _ok(
            await client.post(
                f"{BASE}/countries", headers=admin, json={"code": code, "name_ar": name}
            )
        )
    first = (await client.get(f"{BASE}/countries?limit=2", headers=admin)).json()
    assert len(first["items"]) == 2 and first["next_cursor"] == "2"
    rest = (await client.get(f"{BASE}/countries?limit=2&cursor=2", headers=admin)).json()
    assert len(rest["items"]) == 2 and rest["next_cursor"] is None
    found = (await client.get(f"{BASE}/countries?q=jo", headers=admin)).json()["items"]
    assert [c["code"] for c in found] == ["JO"]
