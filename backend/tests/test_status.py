"""Smoke tests for the status endpoint."""

import pytest
from httpx import ASGITransport, AsyncClient

from backend.api.main import app


@pytest.mark.asyncio
async def test_status_endpoint_returns_ok() -> None:
    """Ensure the status endpoint returns a successful payload."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get("/status")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["app"] == "LLM Agent Template Backend"
    # Environment is set in conftest.py to "testing" for integration tests
    assert payload["environment"] in ["development", "testing"]


@pytest.mark.asyncio
async def test_root_endpoint_returns_message() -> None:
    """Ensure the root endpoint returns an informative payload."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get("/")
    assert response.status_code == 200
    payload = response.json()
    assert payload["message"].startswith("LLM Agent Template backend")
    assert payload["app"] == "LLM Agent Template Backend"


@pytest.mark.asyncio
async def test_security_headers_present() -> None:
    """Ensure security headers are included in responses."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get("/status")
    assert response.status_code == 200
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["X-XSS-Protection"] == "1; mode=block"
    assert "Strict-Transport-Security" in response.headers


@pytest.mark.asyncio
async def test_cors_headers_in_development() -> None:
    """Ensure CORS headers are configured for development."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.options(
            "/status",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
            },
        )
    assert response.status_code == 200
    assert "access-control-allow-origin" in response.headers


@pytest.mark.asyncio
async def test_invalid_endpoint_returns_404() -> None:
    """Ensure invalid endpoints return 404."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get("/invalid-endpoint")
    assert response.status_code == 404


@pytest.mark.asyncio
@pytest.mark.skip(reason="Rate limiting is disabled in test environment")
async def test_rate_limiting_enforced() -> None:
    """Ensure rate limiting blocks excessive requests.

    Note: This test is skipped because rate limiting is disabled in the test
    environment. In production, rate limiting is enforced by SlowAPI middleware.
    """
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        # Make requests exceeding rate limit (default is 10 requests per 60 seconds)
        responses = []
        for _ in range(12):
            response = await client.get("/status")
            responses.append(response.status_code)

        # At least one request should be rate limited
        assert 429 in responses, "Expected at least one request to be rate limited"
