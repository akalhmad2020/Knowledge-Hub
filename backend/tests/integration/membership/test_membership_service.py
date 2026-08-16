from uuid import uuid4

import pytest

from app.infrastructure.database.session import AsyncSessionLocal
from app.modules.memberships.models import MembershipRole
from app.modules.memberships.service import MembershipService
from app.modules.tenants.models import Tenant, TenantStatus
from app.modules.users.models import User


@pytest.mark.asyncio
async def test_create_membership():
    async with AsyncSessionLocal() as session:
        service = MembershipService(session)

        tenant = Tenant(
            id=uuid4(),
            name="Service Tenant",
            slug=f"service-{uuid4().hex[:8]}",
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

        membership = await service.create_membership(
            tenant_id=tenant.id,
            user_id=user.id,
            role=MembershipRole.MEMBER,
        )

        assert membership.id is not None
        assert membership.tenant_id == tenant.id
        assert membership.user_id == user.id
        assert membership.role == MembershipRole.MEMBER
        assert membership.deleted_at is None


@pytest.mark.asyncio
async def test_create_membership_rejects_duplicate():
    async with AsyncSessionLocal() as session:
        service = MembershipService(session)

        tenant = Tenant(
            id=uuid4(),
            name="Duplicate Tenant",
            slug=f"duplicate-{uuid4().hex[:8]}",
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

        await service.create_membership(
            tenant_id=tenant.id,
            user_id=user.id,
            role=MembershipRole.MEMBER,
        )

        with pytest.raises(
            ValueError,
            match="User is already a member of this tenant",
        ):
            await service.create_membership(
                tenant_id=tenant.id,
                user_id=user.id,
                role=MembershipRole.MEMBER,
            )


@pytest.mark.asyncio
async def test_create_membership_after_soft_delete():
    async with AsyncSessionLocal() as session:
        service = MembershipService(session)

        tenant = Tenant(
            id=uuid4(),
            name="Recreate Tenant",
            slug=f"recreate-{uuid4().hex[:8]}",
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

        first_membership = await service.create_membership(
            tenant_id=tenant.id,
            user_id=user.id,
            role=MembershipRole.MEMBER,
        )

        deleted_membership = await service.delete_membership(
            membership_id=first_membership.id,
        )

        assert deleted_membership is not None
        assert deleted_membership.deleted_at is not None

        second_membership = await service.create_membership(
            tenant_id=tenant.id,
            user_id=user.id,
            role=MembershipRole.ADMIN,
        )

        assert second_membership.id != first_membership.id
        assert second_membership.tenant_id == tenant.id
        assert second_membership.user_id == user.id
        assert second_membership.role == MembershipRole.ADMIN
        assert second_membership.deleted_at is None


@pytest.mark.asyncio
async def test_get_membership():
    async with AsyncSessionLocal() as session:
        service = MembershipService(session)

        tenant = Tenant(
            id=uuid4(),
            name="Get Membership Tenant",
            slug=f"get-membership-{uuid4().hex[:8]}",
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

        membership = await service.create_membership(
            tenant_id=tenant.id,
            user_id=user.id,
            role=MembershipRole.ADMIN,
        )

        result = await service.get_membership(
            tenant_id=tenant.id,
            user_id=user.id,
        )

        assert result is not None
        assert result.id == membership.id
        assert result.role == MembershipRole.ADMIN


@pytest.mark.asyncio
async def test_get_membership_returns_none_for_unknown_user():
    async with AsyncSessionLocal() as session:
        service = MembershipService(session)

        tenant = Tenant(
            id=uuid4(),
            name="Unknown Membership Tenant",
            slug=f"unknown-membership-{uuid4().hex[:8]}",
            status=TenantStatus.ACTIVE,
        )

        session.add(tenant)
        await session.flush()

        result = await service.get_membership(
            tenant_id=tenant.id,
            user_id=uuid4(),
        )

        assert result is None


@pytest.mark.asyncio
async def test_get_membership_by_id():
    async with AsyncSessionLocal() as session:
        service = MembershipService(session)

        tenant = Tenant(
            id=uuid4(),
            name="Membership ID Tenant",
            slug=f"membership-id-{uuid4().hex[:8]}",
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

        membership = await service.create_membership(
            tenant_id=tenant.id,
            user_id=user.id,
            role=MembershipRole.OWNER,
        )

        result = await service.get_membership_by_id(
            membership.id
        )

        assert result is not None
        assert result.id == membership.id
        assert result.role == MembershipRole.OWNER


@pytest.mark.asyncio
async def test_update_membership_role():
    async with AsyncSessionLocal() as session:
        service = MembershipService(session)

        tenant = Tenant(
            id=uuid4(),
            name="Update Membership Tenant",
            slug=f"update-membership-{uuid4().hex[:8]}",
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

        membership = await service.create_membership(
            tenant_id=tenant.id,
            user_id=user.id,
            role=MembershipRole.MEMBER,
        )

        updated = await service.update_membership(
            membership_id=membership.id,
            role=MembershipRole.ADMIN,
        )

        assert updated is not None
        assert updated.id == membership.id
        assert updated.role == MembershipRole.ADMIN


@pytest.mark.asyncio
async def test_delete_membership_soft_deletes():
    async with AsyncSessionLocal() as session:
        service = MembershipService(session)

        tenant = Tenant(
            id=uuid4(),
            name="Delete Membership Tenant",
            slug=f"delete-membership-{uuid4().hex[:8]}",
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

        membership = await service.create_membership(
            tenant_id=tenant.id,
            user_id=user.id,
            role=MembershipRole.MEMBER,
        )

        deleted = await service.delete_membership(
            membership_id=membership.id,
        )

        assert deleted is not None
        assert deleted.id == membership.id
        assert deleted.deleted_at is not None

        result = await service.get_membership_by_id(
            membership.id
        )

        assert result is None