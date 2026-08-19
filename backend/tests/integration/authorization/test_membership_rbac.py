
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from app.infrastructure.database.session import AsyncSessionLocal
from app.main import app
from app.modules.auth.jwt import create_access_token
from app.modules.memberships.models import Membership, MembershipRole
from app.modules.tenants.models import Tenant, TenantStatus
from app.modules.users.models import User


async def create_user_and_token(
    session,
    email: str,
) -> tuple[User, str]:
    user = User(
        id=uuid4(),
        email=email,
        password_hash="hashed-password",
        is_active=True,
    )

    session.add(user)
    await session.flush()

    token = create_access_token(user.id)

    return user, token


async def create_tenant(
    session,
) -> Tenant:
    tenant = Tenant(
        id=uuid4(),
        name=f"Membership RBAC Tenant {uuid4().hex[:8]}",
        slug=f"membership-rbac-{uuid4().hex[:12]}",
        status=TenantStatus.ACTIVE,
    )

    session.add(tenant)
    await session.flush()

    return tenant


async def create_membership(
    session,
    tenant_id,
    user_id,
    role: MembershipRole,
) -> Membership:
    membership = Membership(
        id=uuid4(),
        tenant_id=tenant_id,
        user_id=user_id,
        role=role,
    )

    session.add(membership)
    await session.flush()

    return membership


@pytest.mark.asyncio
async def test_member_cannot_list_memberships():
    async with AsyncSessionLocal() as session:
        tenant = await create_tenant(session)

        user, token = await create_user_and_token(
            session,
            f"member-list-{uuid4().hex[:8]}@example.com",
        )

        await create_membership(
            session,
            tenant.id,
            user.id,
            MembershipRole.MEMBER,
        )

        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.get(
            "/api/v1/memberships",
            params={
                "tenant_id": str(tenant.id),
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 403
    assert response.json()["detail"] == "Admin permission required"


@pytest.mark.asyncio
async def test_admin_can_list_memberships():
    async with AsyncSessionLocal() as session:
        tenant = await create_tenant(session)

        user, token = await create_user_and_token(
            session,
            f"admin-list-{uuid4().hex[:8]}@example.com",
        )

        await create_membership(
            session,
            tenant.id,
            user.id,
            MembershipRole.ADMIN,
        )

        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.get(
            "/api/v1/memberships",
            params={
                "tenant_id": str(tenant.id),
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 200
    assert len(response.json()) == 1


@pytest.mark.asyncio
async def test_owner_can_list_memberships():
    async with AsyncSessionLocal() as session:
        tenant = await create_tenant(session)

        user, token = await create_user_and_token(
            session,
            f"owner-list-{uuid4().hex[:8]}@example.com",
        )

        await create_membership(
            session,
            tenant.id,
            user.id,
            MembershipRole.OWNER,
        )

        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.get(
            "/api/v1/memberships",
            params={
                "tenant_id": str(tenant.id),
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 200
    assert len(response.json()) == 1


@pytest.mark.asyncio
async def test_member_cannot_create_membership():
    async with AsyncSessionLocal() as session:
        tenant = await create_tenant(session)

        member, token = await create_user_and_token(
            session,
            f"member-create-{uuid4().hex[:8]}@example.com",
        )

        target_user, _ = await create_user_and_token(
            session,
            f"target-{uuid4().hex[:8]}@example.com",
        )

        await create_membership(
            session,
            tenant.id,
            member.id,
            MembershipRole.MEMBER,
        )

        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.post(
            "/api/v1/memberships",
            json={
                "tenant_id": str(tenant.id),
                "user_id": str(target_user.id),
                "role": MembershipRole.MEMBER.value,
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 403
    assert response.json()["detail"] == "Admin permission required"


@pytest.mark.asyncio
async def test_admin_can_create_membership():
    async with AsyncSessionLocal() as session:
        tenant = await create_tenant(session)

        admin, token = await create_user_and_token(
            session,
            f"admin-create-{uuid4().hex[:8]}@example.com",
        )

        target_user, _ = await create_user_and_token(
            session,
            f"target-admin-{uuid4().hex[:8]}@example.com",
        )

        await create_membership(
            session,
            tenant.id,
            admin.id,
            MembershipRole.ADMIN,
        )

        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.post(
            "/api/v1/memberships",
            json={
                "tenant_id": str(tenant.id),
                "user_id": str(target_user.id),
                "role": MembershipRole.MEMBER.value,
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 201

    data = response.json()

    assert data["tenant_id"] == str(tenant.id)
    assert data["user_id"] == str(target_user.id)
    assert data["role"] == MembershipRole.MEMBER.value


@pytest.mark.asyncio
async def test_owner_can_create_membership():
    async with AsyncSessionLocal() as session:
        tenant = await create_tenant(session)

        owner, token = await create_user_and_token(
            session,
            f"owner-create-{uuid4().hex[:8]}@example.com",
        )

        target_user, _ = await create_user_and_token(
            session,
            f"target-owner-{uuid4().hex[:8]}@example.com",
        )

        await create_membership(
            session,
            tenant.id,
            owner.id,
            MembershipRole.OWNER,
        )

        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.post(
            "/api/v1/memberships",
            json={
                "tenant_id": str(tenant.id),
                "user_id": str(target_user.id),
                "role": MembershipRole.MEMBER.value,
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 201


@pytest.mark.asyncio
async def test_member_cannot_update_membership():
    async with AsyncSessionLocal() as session:
        tenant = await create_tenant(session)

        member, token = await create_user_and_token(
            session,
            f"member-update-{uuid4().hex[:8]}@example.com",
        )

        target_user, _ = await create_user_and_token(
            session,
            f"target-update-{uuid4().hex[:8]}@example.com",
        )

        target_membership = await create_membership(
            session,
            tenant.id,
            target_user.id,
            MembershipRole.MEMBER,
        )

        await create_membership(
            session,
            tenant.id,
            member.id,
            MembershipRole.MEMBER,
        )

        membership_id = target_membership.id

        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.patch(
            f"/api/v1/memberships/{membership_id}",
            params={
                "tenant_id": str(tenant.id),
            },
            json={
                "role": MembershipRole.ADMIN.value,
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 403
    assert response.json()["detail"] == "Admin permission required"


@pytest.mark.asyncio
async def test_admin_can_update_membership():
    async with AsyncSessionLocal() as session:
        tenant = await create_tenant(session)

        admin, token = await create_user_and_token(
            session,
            f"admin-update-{uuid4().hex[:8]}@example.com",
        )

        target_user, _ = await create_user_and_token(
            session,
            f"target-update-admin-{uuid4().hex[:8]}@example.com",
        )

        target_membership = await create_membership(
            session,
            tenant.id,
            target_user.id,
            MembershipRole.MEMBER,
        )

        await create_membership(
            session,
            tenant.id,
            admin.id,
            MembershipRole.ADMIN,
        )

        membership_id = target_membership.id

        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.patch(
            f"/api/v1/memberships/{membership_id}",
            params={
                "tenant_id": str(tenant.id),
            },
            json={
                "role": MembershipRole.ADMIN.value,
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 200
    assert response.json()["role"] == MembershipRole.ADMIN.value


@pytest.mark.asyncio
async def test_member_cannot_delete_membership():
    async with AsyncSessionLocal() as session:
        tenant = await create_tenant(session)

        member, token = await create_user_and_token(
            session,
            f"member-delete-{uuid4().hex[:8]}@example.com",
        )

        target_user, _ = await create_user_and_token(
            session,
            f"target-delete-{uuid4().hex[:8]}@example.com",
        )

        target_membership = await create_membership(
            session,
            tenant.id,
            target_user.id,
            MembershipRole.MEMBER,
        )

        await create_membership(
            session,
            tenant.id,
            member.id,
            MembershipRole.MEMBER,
        )

        membership_id = target_membership.id

        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.delete(
            f"/api/v1/memberships/{membership_id}",
            params={
                "tenant_id": str(tenant.id),
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_admin_cannot_delete_membership():
    async with AsyncSessionLocal() as session:
        tenant = await create_tenant(session)

        admin, token = await create_user_and_token(
            session,
            f"admin-delete-{uuid4().hex[:8]}@example.com",
        )

        target_user, _ = await create_user_and_token(
            session,
            f"target-delete-admin-{uuid4().hex[:8]}@example.com",
        )

        target_membership = await create_membership(
            session,
            tenant.id,
            target_user.id,
            MembershipRole.MEMBER,
        )

        await create_membership(
            session,
            tenant.id,
            admin.id,
            MembershipRole.ADMIN,
        )

        membership_id = target_membership.id

        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.delete(
            f"/api/v1/memberships/{membership_id}",
            params={
                "tenant_id": str(tenant.id),
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 403
    assert response.json()["detail"] == "Owner permission required"


@pytest.mark.asyncio
async def test_owner_can_delete_membership():
    async with AsyncSessionLocal() as session:
        tenant = await create_tenant(session)

        owner, token = await create_user_and_token(
            session,
            f"owner-delete-{uuid4().hex[:8]}@example.com",
        )

        target_user, _ = await create_user_and_token(
            session,
            f"target-delete-owner-{uuid4().hex[:8]}@example.com",
        )

        target_membership = await create_membership(
            session,
            tenant.id,
            target_user.id,
            MembershipRole.MEMBER,
        )

        await create_membership(
            session,
            tenant.id,
            owner.id,
            MembershipRole.OWNER,
        )

        membership_id = target_membership.id

        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.delete(
            f"/api/v1/memberships/{membership_id}",
            params={
                "tenant_id": str(tenant.id),
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 204


@pytest.mark.asyncio
async def test_admin_from_another_tenant_cannot_manage_membership():
    async with AsyncSessionLocal() as session:
        protected_tenant = await create_tenant(session)
        attacker_tenant = await create_tenant(session)

        admin, token = await create_user_and_token(
            session,
            f"cross-tenant-admin-{uuid4().hex[:8]}@example.com",
        )

        target_user, _ = await create_user_and_token(
            session,
            f"cross-tenant-target-{uuid4().hex[:8]}@example.com",
        )

        target_membership = await create_membership(
            session,
            protected_tenant.id,
            target_user.id,
            MembershipRole.MEMBER,
        )

        await create_membership(
            session,
            attacker_tenant.id,
            admin.id,
            MembershipRole.ADMIN,
        )

        membership_id = target_membership.id

        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.patch(
            f"/api/v1/memberships/{membership_id}",
            params={
                "tenant_id": str(protected_tenant.id),
            },
            json={
                "role": MembershipRole.ADMIN.value,
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "User is not a member of this tenant"
    )

