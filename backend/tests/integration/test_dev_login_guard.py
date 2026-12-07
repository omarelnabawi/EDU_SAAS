"""The development-only login must be unreachable outside dev auth (001 T072, D-2).

Startup validation already rejects APP_ENV=production with AUTH_MODE=dev
(tests/unit/test_security.py). These tests prove the route itself also
refuses, as defense in depth, even if validation were bypassed.
"""

from __future__ import annotations

import httpx
import pytest
from app.core.settings import Settings
from app.main import create_app

LOGIN = "/api/v1/dev/login"
BODY = {"email": "student@example.com"}


async def _post_login(settings: Settings) -> httpx.Response:
    app = create_app(settings)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
        return await http.post(LOGIN, json=BODY)


def _assert_refused(response: httpx.Response) -> None:
    assert response.status_code == 403
    body = response.json()
    assert body["error"]["code"] == "dev_auth_disabled"
    assert "access_token" not in body


@pytest.mark.asyncio
async def test_dev_login_works_in_dev_mode(tmp_path) -> None:
    settings = Settings(
        _env_file=None,
        app_env="dev",
        auth_mode="dev",
        database_url=f"sqlite+aiosqlite:///{tmp_path}/guard.db",
        dev_jwt_secret="guard-secret-for-tests-0123456789abcdef",
    )
    response = await _post_login(settings)
    assert response.status_code == 200
    assert response.json()["access_token"]


@pytest.mark.asyncio
async def test_dev_login_refused_when_auth_mode_is_supabase(tmp_path) -> None:
    settings = Settings(
        _env_file=None,
        app_env="dev",
        auth_mode="supabase",
        supabase_url="https://example.supabase.co",
        supabase_jwt_secret="unit-supabase-secret",
        database_url=f"sqlite+aiosqlite:///{tmp_path}/guard.db",
    )
    _assert_refused(await _post_login(settings))


@pytest.mark.asyncio
async def test_dev_login_refused_in_valid_production_config() -> None:
    settings = Settings(
        _env_file=None,
        app_env="production",
        auth_mode="supabase",
        supabase_url="https://example.supabase.co",
        supabase_jwt_secret="unit-supabase-secret",
        database_url="postgresql+psycopg://user:pass@db.invalid:5432/app",
        dev_jwt_secret="not-the-default-secret",
    )
    _assert_refused(await _post_login(settings))


@pytest.mark.asyncio
async def test_dev_login_refused_in_production_even_if_validation_bypassed(tmp_path) -> None:
    # model_construct skips validators: simulates a misconfiguration slipping through.
    settings = Settings.model_construct(
        **{
            **Settings(
                _env_file=None,
                database_url=f"sqlite+aiosqlite:///{tmp_path}/guard.db",
                dev_jwt_secret="guard-secret-for-tests-0123456789abcdef",
            ).model_dump(),
            "app_env": "production",
            "auth_mode": "dev",
        }
    )
    _assert_refused(await _post_login(settings))
