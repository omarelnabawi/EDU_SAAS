import uuid

import jwt
import pytest
from app.core.errors import Unauthorized
from app.core.security import create_dev_token, verify_token
from app.core.settings import Settings


def make_settings(**overrides) -> Settings:
    base = dict(
        _env_file=None,
        app_env="dev",
        auth_mode="dev",
        database_url="sqlite+aiosqlite:///:memory:",
        dev_jwt_secret="unit-secret",
    )
    base.update(overrides)
    return Settings(**base)


@pytest.mark.asyncio
async def test_valid_dev_token_verifies() -> None:
    settings = make_settings()
    subject = uuid.uuid4()
    token = create_dev_token(subject=subject, email="a@b.com", settings=settings)
    user = await verify_token(token, settings)
    assert user.user_id == subject
    assert user.email == "a@b.com"
    assert user.auth_mode == "dev"


@pytest.mark.asyncio
async def test_tampered_token_rejected() -> None:
    settings = make_settings()
    token = create_dev_token(subject=uuid.uuid4(), email="a@b.com", settings=settings)
    tampered = token[:-2] + ("aa" if not token.endswith("aa") else "bb")
    with pytest.raises(Unauthorized):
        await verify_token(tampered, settings)


@pytest.mark.asyncio
async def test_token_signed_with_wrong_secret_rejected() -> None:
    settings = make_settings()
    token = create_dev_token(subject=uuid.uuid4(), email="a@b.com", settings=settings)
    other = make_settings(dev_jwt_secret="different-secret")
    with pytest.raises(Unauthorized):
        await verify_token(token, other)


@pytest.mark.asyncio
async def test_expired_token_rejected() -> None:
    settings = make_settings()
    expired = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "aud": "edu-saas-dev",
            "iss": "edu-saas-dev",
            "exp": 1,
        },
        settings.dev_jwt_secret,
        algorithm="HS256",
    )
    with pytest.raises(Unauthorized):
        await verify_token(expired, settings)


def test_production_config_rejects_dev_auth() -> None:
    with pytest.raises(ValueError):
        make_settings(app_env="production", auth_mode="dev")


def test_production_config_rejects_sqlite() -> None:
    with pytest.raises(ValueError):
        make_settings(
            app_env="production",
            auth_mode="supabase",
            supabase_url="https://example.supabase.co",
            database_url="sqlite+aiosqlite:///./x.db",
            dev_jwt_secret="real-secret",
        )
