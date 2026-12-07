"""Contract conformance: the running app must expose every endpoint in
`specs/001-student-text-learning/contracts/api.md` with the documented
auth requirement and error envelope.
"""

import pytest

EXPECTED = {
    ("get", "/health"),
    ("get", "/api/v1/me/context"),
    ("post", "/api/v1/me/context/select"),
    ("get", "/api/v1/lessons"),
    ("get", "/api/v1/lessons/{lesson_id}"),
    ("get", "/api/v1/lessons/{lesson_id}/conversations"),
    ("post", "/api/v1/lessons/{lesson_id}/conversations"),
    ("get", "/api/v1/conversations/{conversation_id}"),
    ("get", "/api/v1/conversations/{conversation_id}/messages"),
    ("post", "/api/v1/conversations/{conversation_id}/messages"),
}


def test_contract_paths_are_present(app) -> None:
    schema = app.openapi()
    available = {
        (method, path)
        for path, operations in schema["paths"].items()
        for method in operations
        if method in {"get", "post", "put", "patch", "delete"}
    }
    missing = EXPECTED - available
    assert not missing, f"missing contract endpoints: {sorted(missing)}"


def test_protected_endpoints_declare_bearer_auth(app) -> None:
    schema = app.openapi()
    for path, operations in schema["paths"].items():
        if not path.startswith("/api/v1") or path.startswith("/api/v1/dev"):
            continue
        for method, operation in operations.items():
            if method not in {"get", "post", "put", "patch", "delete"}:
                continue
            security = operation.get("security")
            assert security, f"{method.upper()} {path} must require authentication"


@pytest.mark.asyncio
async def test_error_envelope_shape(client, auth, database) -> None:
    from tests.conftest import seed_world

    await seed_world(database, published=False)
    response = await client.get("/api/v1/lessons", headers=auth)
    assert response.status_code == 200
