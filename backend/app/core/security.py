"""Server-side token verification (Supabase JWT or dev-only token)."""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass

import httpx
import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.errors import Unauthorized
from app.core.settings import Settings

_DEV_AUDIENCE = "edu-saas-dev"
_DEV_ISSUER = "edu-saas-dev"

_jwks_cache: dict[str, tuple[float, list[dict]]] = {}
_JWKS_TTL_SECONDS = 3600


@dataclass(frozen=True)
class AuthenticatedUser:
    user_id: uuid.UUID
    email: str | None
    role: str
    auth_mode: str


bearer_scheme = HTTPBearer(auto_error=False)


def create_dev_token(*, subject: uuid.UUID, email: str, settings: Settings) -> str:
    """Issue a development-only token. Never enabled in production."""
    if settings.is_production or settings.auth_mode != "dev":  # pragma: no cover - guarded
        raise Unauthorized("المصادقة التطويرية معطلة.")
    now = int(time.time())
    payload = {
        "sub": str(subject),
        "email": email,
        "role": "authenticated",
        "aud": _DEV_AUDIENCE,
        "iss": _DEV_ISSUER,
        "iat": now,
        "exp": now + 60 * 60 * 12,
    }
    return jwt.encode(payload, settings.dev_jwt_secret, algorithm="HS256")


async def _get_jwks(settings: Settings) -> list[dict]:
    key = settings.supabase_url.rstrip("/")
    cached = _jwks_cache.get(key)
    if cached and cached[0] > time.time():
        return cached[1]
    url = f"{key}/auth/v1/.well-known/jwks.json"
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.get(url)
    response.raise_for_status()
    keys = response.json().get("keys", [])
    _jwks_cache[key] = (time.time() + _JWKS_TTL_SECONDS, keys)
    return keys


def _unverified_header(token: str) -> dict[str, object]:
    try:
        return jwt.get_unverified_header(token)
    except jwt.PyJWTError as exc:
        raise Unauthorized("رمز الدخول غير صالح.") from exc


def _decode_hs256(token: str, settings: Settings) -> AuthenticatedUser:
    issuer = settings.effective_supabase_issuer
    try:
        payload = jwt.decode(
            token,
            settings.supabase_jwt_secret,
            algorithms=["HS256"],
            audience=settings.supabase_jwt_audience or None,
            issuer=issuer,
            options={"verify_iss": bool(issuer)},
        )
    except jwt.PyJWTError as exc:
        raise Unauthorized("رمز الدخول غير صالح.") from exc
    return _to_user(payload, "supabase")


async def _decode_jwks(
    token: str, header: dict[str, object], settings: Settings
) -> AuthenticatedUser:
    kid = header.get("kid")
    keys = await _get_jwks(settings)
    signing_key = next((k for k in keys if kid is None or k.get("kid") == kid), None)
    if signing_key is None:
        raise Unauthorized("مفتاح التحقق غير معروف.")

    # Supabase "new signing keys" are ES256 (EC P-256) by default; legacy
    # asymmetric projects use RS256. PyJWK builds the right key type from the JWK.
    try:
        public_key = jwt.PyJWK(signing_key).key
    except jwt.PyJWTError as exc:
        raise Unauthorized("مفتاح التحقق غير صالح.") from exc

    issuer = settings.effective_supabase_issuer
    try:
        payload = jwt.decode(
            token,
            public_key,
            algorithms=["RS256", "ES256"],
            audience=settings.supabase_jwt_audience or None,
            issuer=issuer,
            options={"verify_iss": bool(issuer)},
        )
    except jwt.PyJWTError as exc:
        raise Unauthorized("رمز الدخول غير صالح.") from exc
    return _to_user(payload, "supabase")


async def verify_token(token: str, settings: Settings) -> AuthenticatedUser:
    if settings.auth_mode == "dev":
        try:
            payload = jwt.decode(
                token,
                settings.dev_jwt_secret,
                algorithms=["HS256"],
                audience=_DEV_AUDIENCE,
                issuer=_DEV_ISSUER,
            )
        except jwt.PyJWTError as exc:
            raise Unauthorized("رمز الدخول غير صالح.") from exc
        return _to_user(payload, "dev")

    header = _unverified_header(token)
    algorithm = header.get("alg")

    # The token header selects the verification key family. A project may keep
    # a legacy HS256 secret while issuing ES256/RS256 tokens (Supabase "new
    # signing keys"); preferring the secret would reject every real token.
    if algorithm == "HS256":
        if not settings.supabase_jwt_secret:
            raise Unauthorized("إعداد التحقق غير مكتمل.")
        return _decode_hs256(token, settings)

    if algorithm in ("RS256", "ES256"):
        return await _decode_jwks(token, header, settings)

    raise Unauthorized("خوارزمية التوقيع غير مدعومة.")


def _to_user(payload: dict, auth_mode: str) -> AuthenticatedUser:
    subject = payload.get("sub")
    if not subject:
        raise Unauthorized("رمز الدخول لا يحتوي على هوية.")
    try:
        user_id = uuid.UUID(subject)
    except (TypeError, ValueError) as exc:
        raise Unauthorized("هوية غير صالحة.") from exc
    return AuthenticatedUser(
        user_id=user_id,
        email=payload.get("email"),
        role=str(payload.get("role", "authenticated")),
        auth_mode=auth_mode,
    )


def get_settings_from(request: Request) -> Settings:
    return request.app.state.settings


async def current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> AuthenticatedUser:
    settings: Settings = request.app.state.settings
    if credentials is None or not credentials.credentials:
        raise Unauthorized()
    return await verify_token(credentials.credentials, settings)
