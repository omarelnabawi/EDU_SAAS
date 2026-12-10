"""Startup validation errors must not leak configuration values (secrets)."""

from __future__ import annotations

import pytest
from app.core.settings import Settings
from pydantic import ValidationError


def test_invalid_production_config_does_not_print_secrets() -> None:
    secret = "super-secret-db-password-123"
    with pytest.raises(ValidationError) as excinfo:
        Settings(
            _env_file=None,  # type: ignore[call-arg]
            app_env="production",
            auth_mode="dev",
            supabase_db_password=secret,
            ai_api_key="gsk_should_not_leak",
        )
    message = str(excinfo.value)
    assert "Invalid production configuration" in message
    assert secret not in message
    assert "gsk_should_not_leak" not in message
