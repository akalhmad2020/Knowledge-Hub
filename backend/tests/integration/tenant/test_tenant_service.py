from uuid import uuid4

import pytest

from app.infrastructure.database.session import AsyncSessionLocal
from app.modules.tenants.models import TenantStatus
from app.modules.tenants.service import TenantService


async def test_create_tenant():
    async with AsyncSessionLocal() as session:
        service = TenantService(session)

        slug = f"acme-{uuid4().hex[:8]}"

        tenant = await service.create_tenant(
            name="Acme",
            slug=slug,
        )

        assert tenant.id is not None
        assert tenant.name == "Acme"
        assert tenant.slug == slug
        assert tenant.status == TenantStatus.ACTIVE


async def test_create_tenant_rejects_duplicate_slug():
    async with AsyncSessionLocal() as session:
        service = TenantService(session)

        slug = f"duplicate-{uuid4().hex[:8]}"

        await service.create_tenant(
            name="First Tenant",
            slug=slug,
        )

        with pytest.raises(ValueError, match="Tenant slug already exists"):
            await service.create_tenant(
                name="Second Tenant",
                slug=slug,
            )
