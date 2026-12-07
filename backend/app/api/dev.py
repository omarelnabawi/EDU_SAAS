"""Development-only login helper.

Disabled unless APP_ENV=dev AND AUTH_MODE=dev. Production sign-in goes through
Supabase Auth from the frontend (contract: Supabase JS used for auth only).
"""

from __future__ import annotations

import uuid

from app.core.errors import Forbidden
from app.core.security import create_dev_token
from fastapi import APIRouter, Request
from pydantic import BaseModel, EmailStr

router = APIRouter(prefix="/dev", tags=["dev"])


class DevLoginRequest(BaseModel):
    email: EmailStr


class DevLoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105
    user_id: str
    email: str


@router.post("/login", response_model=DevLoginResponse)
async def dev_login(payload: DevLoginRequest, request: Request) -> DevLoginResponse:
    settings = request.app.state.settings
    if settings.is_production or settings.auth_mode != "dev":
        raise Forbidden("dev_auth_disabled", "تسجيل الدخول التطويري معطّل.")
    # Deterministic identity so the demo student keeps the same record.
    subject = uuid.uuid5(uuid.NAMESPACE_URL, f"edu-saas:{payload.email.lower()}")
    token = create_dev_token(subject=subject, email=str(payload.email), settings=settings)
    return DevLoginResponse(
        access_token=token, user_id=str(subject), email=str(payload.email)
    )
