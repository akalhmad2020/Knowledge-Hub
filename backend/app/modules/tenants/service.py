
from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.tenants.models import Tenant, TenantStatus
from app.modules.tenants.repository import TenantRepository


class TenantService:
    def __init__(self, session: AsyncSession):
        self.repository = TenantRepository(session)
        self.session = session

    async def create_tenant(
        self,
        name: str,
        slug: str,
        *,
        commit: bool = True,
    ) -> Tenant:
        existing_tenant = await self.repository.get_by_slug(slug)

        if existing_tenant is not None:
            raise ValueError("Tenant slug already exists")

        tenant = Tenant(
            id=uuid4(),
            name=name,
            slug=slug,
            status=TenantStatus.ACTIVE,
        )

        try:
            tenant = await self.repository.create(tenant)

            if commit:
                await self.session.commit()

            return tenant

        except IntegrityError:
            await self.session.rollback()
            raise

    async def get_tenant(
        self,
        tenant_id: UUID,
    ) -> Tenant | None:
        return await self.repository.get_by_id(tenant_id)

