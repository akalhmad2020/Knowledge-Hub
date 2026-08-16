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


@pytest.mark.asyncio
async def test_member_can_access_tenant():
    async with AsyncSessionLocal() as session:
        tenant = Tenant(
            id=uuid4(),
            name="Authorization Tenant",
            slug=f"authorization-{uuid4().hex[:8]}",
            status=TenantStatus.ACTIVE,
        )

        session.add(tenant)
        await session.flush()

        user, token = await create_user_and_token(
            session,
            f"member-{uuid4().hex[:8]}@example.com",
        )

        membership = Membership(
            id=uuid4(),
            tenant_id=tenant.id,
            user_id=user.id,
            role=MembershipRole.MEMBER,
        )

        session.add(membership)
        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.get(
            f"/api/v1/knowledge-bases?tenant_id={tenant.id}",
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 200


@pytest.mark.asyncio
async def test_user_from_another_tenant_is_forbidden():
    async with AsyncSessionLocal() as session:
        tenant = Tenant(
            id=uuid4(),
            name="Protected Tenant",
            slug=f"protected-{uuid4().hex[:8]}",
            status=TenantStatus.ACTIVE,
        )

        session.add(tenant)
        await session.flush()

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
            f"/api/v1/knowledge-bases?tenant_id={tenant.id}",
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "User is not a member of this tenant"
    )