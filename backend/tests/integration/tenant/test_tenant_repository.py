from uuid import uuid4

from app.infrastructure.database.session import AsyncSessionLocal
from app.modules.tenants.models import Tenant, TenantStatus
from app.modules.tenants.repository import TenantRepository


async def test_create_and_get_tenant():
    async with AsyncSessionLocal() as session:
        repository = TenantRepository(session)

        tenant = Tenant(
            id=uuid4(),
            name="Acme",
            slug=f"acme-{uuid4().hex[:8]}",
            status=TenantStatus.ACTIVE,
        )

        created = await repository.create(tenant)
        await session.commit()

        result = await repository.get_by_id(created.id)

        assert result is not None
        assert result.id == created.id
        assert result.name == "Acme"
        assert result.status == TenantStatus.ACTIVE
