"""CORS behaviour for local development (the WSL2 "Failed to fetch" trap)."""

import pytest

WSL_ORIGIN = "http://172.30.151.193:3000"


def _preflight(origin: str) -> dict[str, str]:
    return {
        "Origin": origin,
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "content-type",
    }


@pytest.mark.asyncio
async def test_localhost_origin_is_allowed(client) -> None:
    response = await client.options("/api/v1/dev/login", headers=_preflight("http://localhost:3000"))
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"


@pytest.mark.asyncio
async def test_wsl_lan_origin_is_allowed_in_dev(client) -> None:
    response = await client.options("/api/v1/dev/login", headers=_preflight(WSL_ORIGIN))
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == WSL_ORIGIN


@pytest.mark.asyncio
async def test_unrelated_origin_is_not_allowed(client) -> None:
    response = await client.options(
        "/api/v1/dev/login", headers=_preflight("https://evil.example")
    )
    assert "access-control-allow-origin" not in response.headers
