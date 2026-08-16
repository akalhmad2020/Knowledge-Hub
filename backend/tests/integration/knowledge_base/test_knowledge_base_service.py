from uuid import uuid4

import pytest

from app.infrastructure.database.session import AsyncSessionLocal
from app.modules.knowledge_bases.repository import KnowledgeBaseRepository
from app.modules.knowledge_bases.service import KnowledgeBaseService
from app.modules.tenants.models import Tenant, TenantStatus


@pytest.mark.asyncio
async def test_create_knowledge_base():
    async with AsyncSessionLocal() as session:
        tenant = Tenant(
            id=uuid4(),
            name="Knowledge Base Service Tenant",
            slug=f"kb-service-{uuid4().hex[:8]}",
            status=TenantStatus.ACTIVE,
        )

        session.add(tenant)
        await session.flush()

        repository = KnowledgeBaseRepository(session)
        service = KnowledgeBaseService(repository)

        knowledge_base = await service.create_knowledge_base(
            tenant_id=tenant.id,
            name="Engineering",
            description="Engineering documentation",
        )

        assert knowledge_base is not None
        assert knowledge_base.tenant_id == tenant.id
        assert knowledge_base.name == "Engineering"
        assert knowledge_base.description == "Engineering documentation"


@pytest.mark.asyncio
async def test_create_knowledge_base_rejects_duplicate():
    async with AsyncSessionLocal() as session:
        tenant = Tenant(
            id=uuid4(),
            name="Duplicate KB Tenant",
            slug=f"duplicate-kb-{uuid4().hex[:8]}",
            status=TenantStatus.ACTIVE,
        )

        session.add(tenant)
        await session.flush()

        repository = KnowledgeBaseRepository(session)
        service = KnowledgeBaseService(repository)

        await service.create_knowledge_base(
            tenant_id=tenant.id,
            name="Engineering",
        )

        with pytest.raises(
            ValueError,
            match="Knowledge base with this name already exists",
        ):
            await service.create_knowledge_base(
                tenant_id=tenant.id,
                name="Engineering",
            )


@pytest.mark.asyncio
async def test_get_knowledge_base():
    async with AsyncSessionLocal() as session:
        tenant = Tenant(
            id=uuid4(),
            name="Get KB Tenant",
            slug=f"get-kb-{uuid4().hex[:8]}",
            status=TenantStatus.ACTIVE,
        )

        session.add(tenant)
        await session.flush()

        repository = KnowledgeBaseRepository(session)
        service = KnowledgeBaseService(repository)

        knowledge_base = await service.create_knowledge_base(
            tenant_id=tenant.id,
            name="Product",
        )

        result = await service.get_knowledge_base(
            tenant_id=tenant.id,
            knowledge_base_id=knowledge_base.id,
        )

        assert result is not None
        assert result.id == knowledge_base.id
        assert result.name == "Product"


@pytest.mark.asyncio
async def test_get_knowledge_base_returns_none_for_unknown_id():
    async with AsyncSessionLocal() as session:
        tenant = Tenant(
            id=uuid4(),
            name="Unknown KB Service Tenant",
            slug=f"unknown-kb-service-{uuid4().hex[:8]}",
            status=TenantStatus.ACTIVE,
        )

        session.add(tenant)
        await session.flush()

        repository = KnowledgeBaseRepository(session)
        service = KnowledgeBaseService(repository)

        result = await service.get_knowledge_base(
            tenant_id=tenant.id,
            knowledge_base_id=uuid4(),
        )

        assert result is None


@pytest.mark.asyncio
async def test_get_knowledge_bases():
    async with AsyncSessionLocal() as session:
        tenant = Tenant(
            id=uuid4(),
            name="List KB Tenant",
            slug=f"list-kb-{uuid4().hex[:8]}",
            status=TenantStatus.ACTIVE,
        )

        session.add(tenant)
        await session.flush()

        repository = KnowledgeBaseRepository(session)
        service = KnowledgeBaseService(repository)

        first = await service.create_knowledge_base(
            tenant_id=tenant.id,
            name="Engineering",
        )

        second = await service.create_knowledge_base(
            tenant_id=tenant.id,
            name="HR",
        )

        results = await service.get_knowledge_bases(
            tenant.id,
        )

        assert len(results) == 2
        assert results[0].id == first.id
        assert results[1].id == second.id