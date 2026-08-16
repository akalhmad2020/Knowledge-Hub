from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.mark.asyncio
async def test_create_tenant():
    slug = f"api-test-{uuid4().hex[:8]}"

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        response = await client.post(
            "/api/v1/tenants",
            json={
                "name": "API Test Tenant",
                "slug": slug,
            },
        )

    assert response.status_code == 201

    data = response.json()

    assert data["name"] == "API Test Tenant"
    assert data["slug"] == slug
    assert data["status"] == "active"
    assert "id" in data


@pytest.mark.asyncio
async def test_create_tenant_with_duplicate_slug():
    slug = f"duplicate-api-{uuid4().hex[:8]}"

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        first_response = await client.post(
            "/api/v1/tenants",
            json={
                "name": "First Tenant",
                "slug": slug,
            },
        )

        assert first_response.status_code == 201

        second_response = await client.post(
            "/api/v1/tenants",
            json={
                "name": "Second Tenant",
                "slug": slug,
            },
        )

    assert second_response.status_code == 409
    assert second_response.json()["detail"] == "Tenant slug already exists"
