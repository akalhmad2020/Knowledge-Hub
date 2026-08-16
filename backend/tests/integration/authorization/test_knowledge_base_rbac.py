
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from app.infrastructure.database.session import AsyncSessionLocal
from app.main import app
from app.modules.auth.jwt import create_access_token
from app.modules.knowledge_bases.models import KnowledgeBase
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
        name=f"RBAC Tenant {uuid4().hex[:8]}",
        slug=f"rbac-{uuid4().hex[:12]}",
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


async def create_knowledge_base(
    session,
    tenant_id,
) -> KnowledgeBase:

    knowledge_base = KnowledgeBase(
        id=uuid4(),
        tenant_id=tenant_id,
        name=f"Knowledge Base {uuid4().hex[:8]}",
        description="RBAC test knowledge base",
    )

    session.add(knowledge_base)
    await session.flush()

    return knowledge_base


@pytest.mark.asyncio
async def test_member_can_read_knowledge_bases():

    async with AsyncSessionLocal() as session:

        tenant = await create_tenant(session)

        user, token = await create_user_and_token(
            session,
            f"member-read-{uuid4().hex[:8]}@example.com",
        )

        await create_membership(
            session,
            tenant.id,
            user.id,
            MembershipRole.MEMBER,
        )

        await create_knowledge_base(
            session,
            tenant.id,
        )

        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:

        response = await client.get(
            "/api/v1/knowledge-bases",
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
async def test_member_cannot_create_knowledge_base():

    async with AsyncSessionLocal() as session:

        tenant = await create_tenant(session)

        user, token = await create_user_and_token(
            session,
            f"member-create-{uuid4().hex[:8]}@example.com",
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

        response = await client.post(
            "/api/v1/knowledge-bases",
            params={
                "tenant_id": str(tenant.id),
            },
            json={
                "name": "Member KB",
                "description": "Should not be created",
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 403
    assert response.json()["detail"] == "Admin permission required"


@pytest.mark.asyncio
async def test_admin_can_create_knowledge_base():

    async with AsyncSessionLocal() as session:

        tenant = await create_tenant(session)

        user, token = await create_user_and_token(
            session,
            f"admin-create-{uuid4().hex[:8]}@example.com",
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

        response = await client.post(
            "/api/v1/knowledge-bases",
            params={
                "tenant_id": str(tenant.id),
            },
            json={
                "name": "Admin KB",
                "description": "Created by admin",
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 201

    data = response.json()

    assert data["name"] == "Admin KB"
    assert data["description"] == "Created by admin"
    assert data["tenant_id"] == str(tenant.id)


@pytest.mark.asyncio
async def test_admin_can_update_knowledge_base():

    async with AsyncSessionLocal() as session:

        tenant = await create_tenant(session)

        user, token = await create_user_and_token(
            session,
            f"admin-update-{uuid4().hex[:8]}@example.com",
        )

        await create_membership(
            session,
            tenant.id,
            user.id,
            MembershipRole.ADMIN,
        )

        knowledge_base = await create_knowledge_base(
            session,
            tenant.id,
        )

        knowledge_base_id = knowledge_base.id

        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:

        response = await client.patch(
            f"/api/v1/knowledge-bases/{knowledge_base_id}",
            params={
                "tenant_id": str(tenant.id),
            },
            json={
                "name": "Updated by Admin",
                "description": "Updated description",
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 200

    data = response.json()

    assert data["name"] == "Updated by Admin"
    assert data["description"] == "Updated description"


@pytest.mark.asyncio
async def test_member_cannot_update_knowledge_base():

    async with AsyncSessionLocal() as session:

        tenant = await create_tenant(session)

        user, token = await create_user_and_token(
            session,
            f"member-update-{uuid4().hex[:8]}@example.com",
        )

        await create_membership(
            session,
            tenant.id,
            user.id,
            MembershipRole.MEMBER,
        )

        knowledge_base = await create_knowledge_base(
            session,
            tenant.id,
        )

        knowledge_base_id = knowledge_base.id

        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:

        response = await client.patch(
            f"/api/v1/knowledge-bases/{knowledge_base_id}",
            params={
                "tenant_id": str(tenant.id),
            },
            json={
                "name": "Member Attempt",
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 403
    assert response.json()["detail"] == "Admin permission required"


@pytest.mark.asyncio
async def test_admin_cannot_delete_knowledge_base():

    async with AsyncSessionLocal() as session:

        tenant = await create_tenant(session)

        user, token = await create_user_and_token(
            session,
            f"admin-delete-{uuid4().hex[:8]}@example.com",
        )

        await create_membership(
            session,
            tenant.id,
            user.id,
            MembershipRole.ADMIN,
        )

        knowledge_base = await create_knowledge_base(
            session,
            tenant.id,
        )

        knowledge_base_id = knowledge_base.id

        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:

        response = await client.delete(
            f"/api/v1/knowledge-bases/{knowledge_base_id}",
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
async def test_owner_can_delete_knowledge_base():

    async with AsyncSessionLocal() as session:

        tenant = await create_tenant(session)

        user, token = await create_user_and_token(
            session,
            f"owner-delete-{uuid4().hex[:8]}@example.com",
        )

        await create_membership(
            session,
            tenant.id,
            user.id,
            MembershipRole.OWNER,
        )

        knowledge_base = await create_knowledge_base(
            session,
            tenant.id,
        )

        knowledge_base_id = knowledge_base.id

        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:

        response = await client.delete(
            f"/api/v1/knowledge-bases/{knowledge_base_id}",
            params={
                "tenant_id": str(tenant.id),
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 204

    async with AsyncSessionLocal() as session:

        result = await session.get(
            KnowledgeBase,
            knowledge_base_id,
        )

        assert result is not None
        assert result.deleted_at is not None


@pytest.mark.asyncio
async def test_non_member_cannot_access_knowledge_bases():

    async with AsyncSessionLocal() as session:

        tenant = await create_tenant(session)

        user, token = await create_user_and_token(
            session,
            f"outsider-{uuid4().hex[:8]}@example.com",
        )

        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:

        response = await client.get(
            "/api/v1/knowledge-bases",
            params={
                "tenant_id": str(tenant.id),
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "User is not a member of this tenant"
    )

