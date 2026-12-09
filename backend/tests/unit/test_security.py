import json
import time
import uuid

import jwt
import pytest
from app.core import security
from app.core.errors import Unauthorized
from app.core.security import create_dev_token, verify_token
from app.core.settings import Settings
from cryptography.hazmat.primitives.asymmetric import ec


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


# --- Supabase algorithm dispatch (T005) -------------------------------------

_SUPABASE_URL = "https://project.supabase.co"
_SUPABASE_ISSUER = f"{_SUPABASE_URL}/auth/v1"
_LEGACY_SECRET = "legacy-hs256-secret"


def _supabase_settings() -> Settings:
    return make_settings(
        auth_mode="supabase",
        supabase_url=_SUPABASE_URL,
        supabase_jwt_secret=_LEGACY_SECRET,
        supabase_jwt_audience="authenticated",
    )


def _es256_material() -> tuple[ec.EllipticCurvePrivateKey, dict[str, object]]:
    private_key = ec.generate_private_key(ec.SECP256R1())
    jwk: dict[str, object] = json.loads(
        jwt.algorithms.ECAlgorithm.to_jwk(private_key.public_key())
    )
    jwk.update({"kid": "test-kid", "alg": "ES256", "use": "sig"})
    return private_key, jwk


def _es256_token(
    private_key: ec.EllipticCurvePrivateKey,
    *,
    expires_in: int = 3600,
    issuer: str = _SUPABASE_ISSUER,
    kid: str = "test-kid",
) -> str:
    now = int(time.time())
    return jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "email": "student@example.com",
            "role": "authenticated",
            "aud": "authenticated",
            "iss": issuer,
            "iat": now,
            "exp": now + expires_in,
        },
        private_key,
        algorithm="ES256",
        headers={"kid": kid},
    )


@pytest.mark.asyncio
async def test_es256_token_verifies_despite_legacy_hs256_secret(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A project may keep a legacy secret while issuing ES256 tokens."""
    private_key, jwk = _es256_material()

    async def fake_jwks(_settings: Settings) -> list[dict]:
        return [jwk]

    monkeypatch.setattr(security, "_get_jwks", fake_jwks)
    user = await verify_token(_es256_token(private_key), _supabase_settings())
    assert user.email == "student@example.com"
    assert user.auth_mode == "supabase"
    assert user.role == "authenticated"


@pytest.mark.asyncio
async def test_tampered_es256_token_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    private_key, jwk = _es256_material()

    async def fake_jwks(_settings: Settings) -> list[dict]:
        return [jwk]

    monkeypatch.setattr(security, "_get_jwks", fake_jwks)
    token = _es256_token(private_key)
    header, payload, signature = token.split(".")
    replacement = "A" if signature[0] != "A" else "B"
    tampered = f"{header}.{payload}.{replacement}{signature[1:]}"
    with pytest.raises(Unauthorized):
        await verify_token(tampered, _supabase_settings())


@pytest.mark.asyncio
async def test_expired_es256_token_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    private_key, jwk = _es256_material()

    async def fake_jwks(_settings: Settings) -> list[dict]:
        return [jwk]

    monkeypatch.setattr(security, "_get_jwks", fake_jwks)
    with pytest.raises(Unauthorized):
        await verify_token(_es256_token(private_key, expires_in=-60), _supabase_settings())


@pytest.mark.asyncio
async def test_unknown_kid_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    private_key, jwk = _es256_material()

    async def fake_jwks(_settings: Settings) -> list[dict]:
        return [jwk]

    monkeypatch.setattr(security, "_get_jwks", fake_jwks)
    with pytest.raises(Unauthorized):
        await verify_token(
            _es256_token(private_key, kid="other-kid"), _supabase_settings()
        )


@pytest.mark.asyncio
async def test_hs256_token_still_verifies_when_header_requests_it() -> None:
    settings = _supabase_settings()
    now = int(time.time())
    token = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "email": "legacy@example.com",
            "role": "authenticated",
            "aud": "authenticated",
            "iss": _SUPABASE_ISSUER,
            "iat": now,
            "exp": now + 3600,
        },
        _LEGACY_SECRET,
        algorithm="HS256",
    )
    user = await verify_token(token, settings)
    assert user.email == "legacy@example.com"
    assert user.auth_mode == "supabase"


@pytest.mark.asyncio
async def test_unsupported_algorithm_rejected() -> None:
    settings = _supabase_settings()
    token = jwt.encode(
        {"sub": str(uuid.uuid4()), "aud": "authenticated"},
        _LEGACY_SECRET,
        algorithm="HS512",
    )
    with pytest.raises(Unauthorized):
        await verify_token(token, settings)
