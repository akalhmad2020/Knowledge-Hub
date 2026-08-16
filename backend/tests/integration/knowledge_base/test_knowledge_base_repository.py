from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.infrastructure.database.session import AsyncSessionLocal
from app.modules.knowledge_bases.models import KnowledgeBase
from app.modules.knowledge_bases.repository import KnowledgeBaseRepository
from app.modules.tenants.models import Tenant, TenantStatus
from app.modules.users.models import User


@pytest.mark.asyncio
async def test_create_and_get_knowledge_base():
    async with AsyncSessionLocal() as session:
        tenant = Tenant(
            id=uuid4(),
            name="Knowledge Base Tenant",
            slug=f"kb-{uuid4().hex[:8]}",
            status=TenantStatus.ACTIVE,
        )

        user = User(
            id=uuid4(),
            email=f"user-{uuid4().hex[:8]}@example.com",
            password_hash="hashed-password",
            is_active=True,
        )

        session.add_all([tenant, user])
        await session.flush()

        knowledge_base = KnowledgeBase(
            id=uuid4(),
            tenant_id=tenant.id,
            name="Engineering",
            description="Engineering documentation",
        )

        repository = KnowledgeBaseRepository(session)

        created = await repository.create(knowledge_base)
        await session.commit()

        result = await repository.get_by_id(
            knowledge_base_id=created.id,
            tenant_id=tenant.id,
        )

        assert result is not None
        assert result.id == created.id
        assert result.tenant_id == tenant.id
        assert result.name == "Engineering"
        assert result.description == "Engineering documentation"


@pytest.mark.asyncio
async def test_get_knowledge_base_returns_none_for_unknown_id():
    async with AsyncSessionLocal() as session:
        tenant = Tenant(
            id=uuid4(),
            name="Unknown KB Tenant",
            slug=f"unknown-kb-{uuid4().hex[:8]}",
            status=TenantStatus.ACTIVE,
        )

        session.add(tenant)
        await session.flush()

        repository = KnowledgeBaseRepository(session)

        result = await repository.get_by_id(
            knowledge_base_id=uuid4(),
            tenant_id=tenant.id,
        )

        assert result is None


@pytest.mark.asyncio
async def test_get_knowledge_base_by_tenant_and_name():
    async with AsyncSessionLocal() as session:
        tenant = Tenant(
            id=uuid4(),
            name="Lookup Tenant",
            slug=f"lookup-{uuid4().hex[:8]}",
            status=TenantStatus.ACTIVE,
        )

        session.add(tenant)
        await session.flush()

        knowledge_base = KnowledgeBase(
            id=uuid4(),
            tenant_id=tenant.id,
            name="HR",
            description="Human resources documentation",
        )

        repository = KnowledgeBaseRepository(session)

        await repository.create(knowledge_base)
        await session.commit()

        result = await repository.get_by_tenant_and_name(
            tenant_id=tenant.id,
            name="HR",
        )

        assert result is not None
        assert result.id == knowledge_base.id
        assert result.tenant_id == tenant.id
        assert result.name == "HR"


@pytest.mark.asyncio
async def test_get_all_by_tenant_ignores_soft_deleted():
    async with AsyncSessionLocal() as session:
        tenant = Tenant(
            id=uuid4(),
            name="Soft Delete Tenant",
            slug=f"soft-delete-{uuid4().hex[:8]}",
            status=TenantStatus.ACTIVE,
        )

        session.add(tenant)
        await session.flush()

        active_knowledge_base = KnowledgeBase(
            id=uuid4(),
            tenant_id=tenant.id,
            name="Active KB",
            description="Active knowledge base",
        )

        deleted_knowledge_base = KnowledgeBase(
            id=uuid4(),
            tenant_id=tenant.id,
            name="Deleted KB",
            description="Deleted knowledge base",
            deleted_at=datetime.now(UTC),
        )

        repository = KnowledgeBaseRepository(session)

        await repository.create(active_knowledge_base)
        await repository.create(deleted_knowledge_base)
        await session.commit()

        results = await repository.get_all_by_tenant(
            tenant.id,
        )

        assert len(results) == 1
        assert results[0].id == active_knowledge_base.id
        assert results[0].name == "Active KB"


@pytest.mark.asyncio
async def test_get_all_by_tenant_does_not_return_other_tenant_data():
    async with AsyncSessionLocal() as session:
        first_tenant = Tenant(
            id=uuid4(),
            name="First Tenant",
            slug=f"first-{uuid4().hex[:8]}",
            status=TenantStatus.ACTIVE,
        )

        second_tenant = Tenant(
            id=uuid4(),
            name="Second Tenant",
            slug=f"second-{uuid4().hex[:8]}",
            status=TenantStatus.ACTIVE,
        )

        session.add_all([first_tenant, second_tenant])
        await session.flush()

        first_knowledge_base = KnowledgeBase(
            id=uuid4(),
            tenant_id=first_tenant.id,
            name="First KB",
        )

        second_knowledge_base = KnowledgeBase(
            id=uuid4(),
            tenant_id=second_tenant.id,
            name="Second KB",
        )

        repository = KnowledgeBaseRepository(session)

        await repository.create(first_knowledge_base)
        await repository.create(second_knowledge_base)
        await session.commit()

        results = await repository.get_all_by_tenant(
            first_tenant.id,
        )

        assert len(results) == 1
        assert results[0].id == first_knowledge_base.id
        assert results[0].tenant_id == first_tenant.id
        assert results[0].name == "First KB"