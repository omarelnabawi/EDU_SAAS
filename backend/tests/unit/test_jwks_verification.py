"""Supabase asymmetric tokens: ES256 (new signing keys) and RS256 (legacy)."""

import json
import time
import uuid

import jwt
import pytest
from app.core import security
from app.core.errors import Unauthorized
from app.core.security import verify_token
from app.core.settings import Settings
from cryptography.hazmat.primitives.asymmetric import ec, rsa

ISSUER = "https://example.supabase.co/auth/v1"


def _settings() -> Settings:
    return Settings(
        _env_file=None,
        app_env="dev",
        auth_mode="supabase",
        supabase_url="https://example.supabase.co",
        supabase_jwt_secret="",
        supabase_jwt_issuer=ISSUER,
        database_url="sqlite+aiosqlite:///:memory:",
    )


def _claims(subject: uuid.UUID) -> dict:
    now = int(time.time())
    return {
        "sub": str(subject),
        "email": "a@b.com",
        "aud": "authenticated",
        "iss": ISSUER,
        "iat": now,
        "exp": now + 600,
    }


def _jwk(private_key, algorithm: str, kid: str) -> dict:
    algo = jwt.get_algorithm_by_name(algorithm)
    jwk = json.loads(algo.to_jwk(private_key.public_key()))
    jwk.update({"kid": kid, "alg": algorithm, "use": "sig"})
    return jwk


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("algorithm", "private_key"),
    [
        ("ES256", ec.generate_private_key(ec.SECP256R1())),
        ("RS256", rsa.generate_private_key(public_exponent=65537, key_size=2048)),
    ],
)
async def test_asymmetric_supabase_token_verifies(monkeypatch, algorithm, private_key) -> None:
    subject = uuid.uuid4()
    jwk = _jwk(private_key, algorithm, "key-1")

    async def fake_jwks(_settings):
        return [jwk]

    monkeypatch.setattr(security, "_get_jwks", fake_jwks)
    token = jwt.encode(_claims(subject), private_key, algorithm=algorithm, headers={"kid": "key-1"})

    user = await verify_token(token, _settings())
    assert user.user_id == subject
    assert user.auth_mode == "supabase"


@pytest.mark.asyncio
async def test_token_from_another_key_is_rejected(monkeypatch) -> None:
    trusted = ec.generate_private_key(ec.SECP256R1())
    attacker = ec.generate_private_key(ec.SECP256R1())

    async def fake_jwks(_settings):
        return [_jwk(trusted, "ES256", "key-1")]

    monkeypatch.setattr(security, "_get_jwks", fake_jwks)
    forged = jwt.encode(
        _claims(uuid.uuid4()), attacker, algorithm="ES256", headers={"kid": "key-1"}
    )
    with pytest.raises(Unauthorized):
        await verify_token(forged, _settings())


@pytest.mark.asyncio
async def test_wrong_issuer_is_rejected(monkeypatch) -> None:
    key = ec.generate_private_key(ec.SECP256R1())

    async def fake_jwks(_settings):
        return [_jwk(key, "ES256", "key-1")]

    monkeypatch.setattr(security, "_get_jwks", fake_jwks)
    claims = _claims(uuid.uuid4()) | {"iss": "https://evil.example/auth/v1"}
    token = jwt.encode(claims, key, algorithm="ES256", headers={"kid": "key-1"})
    with pytest.raises(Unauthorized):
        await verify_token(token, _settings())
