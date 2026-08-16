from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.infrastructure.database.session import AsyncSessionLocal
from app.modules.memberships.models import Membership, MembershipRole
from app.modules.memberships.repository import MembershipRepository
from app.modules.tenants.models import Tenant, TenantStatus
from app.modules.users.models import User


@pytest.mark.asyncio
async def test_create_and_get_membership():
    async with AsyncSessionLocal() as session:
        repository = MembershipRepository(session)

        tenant = Tenant(
            id=uuid4(),
            name="Membership Tenant",
            slug=f"membership-{uuid4().hex[:8]}",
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

        membership = Membership(
            id=uuid4(),
            tenant_id=tenant.id,
            user_id=user.id,
            role=MembershipRole.MEMBER,
        )

        created = await repository.create(membership)
        await session.commit()

        result = await repository.get_by_tenant_and_user(
            tenant_id=tenant.id,
            user_id=user.id,
        )

        assert result is not None
        assert result.id == created.id
        assert result.tenant_id == tenant.id
        assert result.user_id == user.id
        assert result.role == MembershipRole.MEMBER


@pytest.mark.asyncio
async def test_get_membership_returns_none_for_unknown_user():
    async with AsyncSessionLocal() as session:
        repository = MembershipRepository(session)

        tenant = Tenant(
            id=uuid4(),
            name="Unknown User Tenant",
            slug=f"unknown-user-{uuid4().hex[:8]}",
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

        result = await repository.get_by_tenant_and_user(
            tenant_id=tenant.id,
            user_id=uuid4(),
        )

        assert result is None


@pytest.mark.asyncio
async def test_get_membership_ignores_soft_deleted_membership():
    async with AsyncSessionLocal() as session:
        repository = MembershipRepository(session)

        tenant = Tenant(
            id=uuid4(),
            name="Deleted Membership Tenant",
            slug=f"deleted-membership-{uuid4().hex[:8]}",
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

        membership = Membership(
            id=uuid4(),
            tenant_id=tenant.id,
            user_id=user.id,
            role=MembershipRole.MEMBER,
            deleted_at=datetime.now(UTC),
        )

        await repository.create(membership)
        await session.commit()

        result = await repository.get_by_tenant_and_user(
            tenant_id=tenant.id,
            user_id=user.id,
        )

        assert result is None


@pytest.mark.asyncio
async def test_get_membership_by_id():
    async with AsyncSessionLocal() as session:
        repository = MembershipRepository(session)

        tenant = Tenant(
            id=uuid4(),
            name="Get By ID Tenant",
            slug=f"get-by-id-{uuid4().hex[:8]}",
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

        membership = Membership(
            id=uuid4(),
            tenant_id=tenant.id,
            user_id=user.id,
            role=MembershipRole.OWNER,
        )

        created = await repository.create(membership)
        await session.commit()

        result = await repository.get_by_id(created.id)

        assert result is not None
        assert result.id == created.id
        assert result.tenant_id == tenant.id
        assert result.user_id == user.id
        assert result.role == MembershipRole.OWNER
@pytest.mark.asyncio
async def test_create_membership_after_soft_delete():
    async with AsyncSessionLocal() as session:
        repository = MembershipRepository(session)

        tenant = Tenant(
            id=uuid4(),
            name="Recreate Repository Tenant",
            slug=f"recreate-repository-{uuid4().hex[:8]}",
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

        first = Membership(
            id=uuid4(),
            tenant_id=tenant.id,
            user_id=user.id,
            role=MembershipRole.MEMBER,
        )

        await repository.create(first)
        await session.commit()

        await repository.delete(first)
        await session.commit()

        second = Membership(
            id=uuid4(),
            tenant_id=tenant.id,
            user_id=user.id,
            role=MembershipRole.ADMIN,
        )

        created = await repository.create(second)
        await session.commit()

        assert created.id != first.id
        assert created.tenant_id == tenant.id
        assert created.user_id == user.id
        assert created.role == MembershipRole.ADMIN