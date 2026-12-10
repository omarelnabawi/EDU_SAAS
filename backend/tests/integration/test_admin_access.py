"""002 US1: bootstrap the first admin and protect admin access (T020, T021)."""

from __future__ import annotations

import time
import uuid

import jwt
import pytest
from app.core.security import _DEV_AUDIENCE, _DEV_ISSUER
from app.models_registry import AdminAuditLog, AdminUser, Student
from app.modules.admin.service import BootstrapRefused, bootstrap_first_admin
from sqlalchemy import func, select

from tests.conftest import token_for

ADMIN_EMAIL = "admin@example.com"
SECOND_EMAIL = "second.admin@example.com"


def dev_id(email: str) -> uuid.UUID:
    return uuid.uuid5(uuid.NAMESPACE_URL, f"edu-saas:{email.lower()}")


def bearer(email: str, settings) -> dict[str, str]:
    return {"Authorization": f"Bearer {token_for(email, settings)}"}


async def _bootstrap(database, email: str = ADMIN_EMAIL) -> None:
    async with database.transaction() as session:
        await bootstrap_first_admin(session, user_id=dev_id(email), email=email)


async def _count(database, model) -> int:
    async with database.session() as session:
        return (await session.execute(select(func.count()).select_from(model))).scalar_one()


@pytest.mark.asyncio
async def test_bootstrap_runs_once(database) -> None:
    await _bootstrap(database)
    with pytest.raises(BootstrapRefused):
        await _bootstrap(database, SECOND_EMAIL)
    assert await _count(database, AdminUser) == 1
    async with database.session() as session:
        entry = (await session.execute(select(AdminAuditLog))).scalar_one()
    assert entry.action == "admin.bootstrap"


@pytest.mark.asyncio
async def test_student_is_refused_and_no_student_row_is_created(client, database, auth) -> None:
    await _bootstrap(database)
    for path in ("/api/v1/admin/me", "/api/v1/admin/admins", "/api/v1/admin/audit-log"):
        response = await client.get(path, headers=auth)
        assert response.status_code == 403, path
        assert response.json()["error"]["code"] == "admin_required"
    assert await _count(database, Student) == 0


@pytest.mark.asyncio
async def test_token_role_claim_is_ignored(client, database, settings) -> None:
    await _bootstrap(database)
    now = int(time.time())
    forged = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "email": "x@example.com",
            "role": "admin",
            "app_metadata": {"role": "admin"},
            "aud": _DEV_AUDIENCE,
            "iss": _DEV_ISSUER,
            "iat": now,
            "exp": now + 600,
        },
        settings.dev_jwt_secret,
        algorithm="HS256",
    )
    response = await client.get(
        "/api/v1/admin/me", headers={"Authorization": f"Bearer {forged}"}
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_unauthenticated_is_401(client) -> None:
    assert (await client.get("/api/v1/admin/me")).status_code == 401


@pytest.mark.asyncio
async def test_grant_list_revoke_and_last_admin(client, database, settings) -> None:
    await _bootstrap(database)
    admin = bearer(ADMIN_EMAIL, settings)

    me = await client.get("/api/v1/admin/me", headers=admin)
    assert me.status_code == 200
    assert me.json() == {
        "user_id": str(dev_id(ADMIN_EMAIL)),
        "email": ADMIN_EMAIL,
        "is_admin": True,
    }

    granted = await client.post(
        "/api/v1/admin/admins",
        headers=admin,
        json={"user_id": str(dev_id(SECOND_EMAIL)), "email": SECOND_EMAIL},
    )
    assert granted.status_code == 201, granted.text
    duplicate = await client.post(
        "/api/v1/admin/admins",
        headers=admin,
        json={"user_id": str(dev_id(SECOND_EMAIL)), "email": SECOND_EMAIL},
    )
    assert duplicate.status_code == 409

    listed = await client.get("/api/v1/admin/admins", headers=admin)
    assert {row["email"] for row in listed.json()["items"]} == {ADMIN_EMAIL, SECOND_EMAIL}

    # The second admin works, then revokes the first one.
    second = bearer(SECOND_EMAIL, settings)
    revoked = await client.post(
        f"/api/v1/admin/admins/{dev_id(ADMIN_EMAIL)}/revoke", headers=second
    )
    assert revoked.status_code == 200
    assert revoked.json()["is_active"] is False
    assert (await client.get("/api/v1/admin/me", headers=admin)).status_code == 403

    # The last active admin cannot be revoked.
    last = await client.post(f"/api/v1/admin/admins/{dev_id(SECOND_EMAIL)}/revoke", headers=second)
    assert last.status_code == 409
    assert last.json()["error"]["code"] == "last_admin"

    audit = await client.get("/api/v1/admin/audit-log", headers=second)
    actions = [row["action"] for row in audit.json()["items"]]
    assert actions.count("admin.grant") == 1
    assert actions.count("admin.revoke") == 1
    assert "admin.bootstrap" in actions


@pytest.mark.asyncio
async def test_failed_write_leaves_no_audit_row(client, database, settings) -> None:
    await _bootstrap(database)
    before = await _count(database, AdminAuditLog)
    response = await client.post(
        f"/api/v1/admin/admins/{dev_id(ADMIN_EMAIL)}/revoke", headers=bearer(ADMIN_EMAIL, settings)
    )
    assert response.status_code == 409
    assert await _count(database, AdminAuditLog) == before


def test_admin_api_never_exposes_learning_data(app) -> None:
    """FR-005 / T021: no admin response model has transcript-like fields."""
    schema = app.openapi()
    forbidden = {"content", "messages", "summary", "summary_text", "transcript", "learning_profile"}
    components = schema["components"]["schemas"]

    def fields(ref: str) -> set[str]:
        return set(components[ref.split("/")[-1]].get("properties", {}))

    for path, methods in schema["paths"].items():
        if not path.startswith("/api/v1/admin"):
            continue
        for operation in methods.values():
            for response in operation.get("responses", {}).values():
                ref = response.get("content", {}).get("application/json", {}).get("schema", {})
                if "$ref" in ref:
                    names = fields(ref["$ref"])
                    model = components[ref["$ref"].split("/")[-1]]
                    for prop in model.get("properties", {}).values():
                        items = prop.get("items", {})
                        if "$ref" in items:
                            names |= fields(items["$ref"])
                    assert not names & forbidden, (path, names & forbidden)
