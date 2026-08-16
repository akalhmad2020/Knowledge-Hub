
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from app.infrastructure.database.session import AsyncSessionLocal
from app.main import app
from app.modules.auth.jwt import create_access_token
from app.modules.documents.models import Document, DocumentStatus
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
        name=f"Document RBAC Tenant {uuid4().hex[:8]}",
        slug=f"document-rbac-{uuid4().hex[:12]}",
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
        name=f"Documents KB {uuid4().hex[:8]}",
        description="Document RBAC test knowledge base",
    )

    session.add(knowledge_base)
    await session.flush()

    return knowledge_base


async def create_document(
    session,
    tenant_id,
    knowledge_base_id,
    uploaded_by,
) -> Document:
    document = Document(
        id=uuid4(),
        tenant_id=tenant_id,
        knowledge_base_id=knowledge_base_id,
        uploaded_by=uploaded_by,
        filename="rbac-test.pdf",
        storage_key=f"documents/{uuid4()}",
        content_type="application/pdf",
        file_size=1024,
        status=DocumentStatus.READY,
    )

    session.add(document)
    await session.flush()

    return document


@pytest.mark.asyncio
async def test_member_can_read_documents():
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

        knowledge_base = await create_knowledge_base(
            session,
            tenant.id,
        )

        await create_document(
            session,
            tenant.id,
            knowledge_base.id,
            user.id,
        )

        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.get(
            "/api/v1/documents",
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
async def test_member_can_read_document_by_id():
    async with AsyncSessionLocal() as session:
        tenant = await create_tenant(session)

        user, token = await create_user_and_token(
            session,
            f"member-document-{uuid4().hex[:8]}@example.com",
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

        document = await create_document(
            session,
            tenant.id,
            knowledge_base.id,
            user.id,
        )

        document_id = document.id

        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.get(
            f"/api/v1/documents/{document_id}",
            params={
                "tenant_id": str(tenant.id),
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 200
    assert response.json()["id"] == str(document_id)


@pytest.mark.asyncio
async def test_member_can_read_documents_by_knowledge_base():
    async with AsyncSessionLocal() as session:
        tenant = await create_tenant(session)

        user, token = await create_user_and_token(
            session,
            f"member-kb-{uuid4().hex[:8]}@example.com",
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

        await create_document(
            session,
            tenant.id,
            knowledge_base.id,
            user.id,
        )

        knowledge_base_id = knowledge_base.id

        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.get(
            f"/api/v1/documents/knowledge-base/{knowledge_base_id}",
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
async def test_member_cannot_create_document():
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
        response = await client.post(
            "/api/v1/documents",
            params={
                "tenant_id": str(tenant.id),
                "uploaded_by": str(user.id),
            },
            json={
                "knowledge_base_id": str(knowledge_base_id),
                "filename": "member.pdf",
                "storage_key": f"documents/{uuid4()}",
                "content_type": "application/pdf",
                "file_size": 100,
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 403
    assert response.json()["detail"] == "Admin permission required"


@pytest.mark.asyncio
async def test_admin_can_create_document():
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
        response = await client.post(
            "/api/v1/documents",
            params={
                "tenant_id": str(tenant.id),
                "uploaded_by": str(user.id),
            },
            json={
                "knowledge_base_id": str(knowledge_base_id),
                "filename": "admin.pdf",
                "storage_key": f"documents/{uuid4()}",
                "content_type": "application/pdf",
                "file_size": 100,
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 201

    data = response.json()

    assert data["tenant_id"] == str(tenant.id)
    assert data["knowledge_base_id"] == str(knowledge_base_id)
    assert data["uploaded_by"] == str(user.id)
    assert data["filename"] == "admin.pdf"


@pytest.mark.asyncio
async def test_member_cannot_upload_document():
    async with AsyncSessionLocal() as session:
        tenant = await create_tenant(session)

        user, token = await create_user_and_token(
            session,
            f"member-upload-{uuid4().hex[:8]}@example.com",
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
        response = await client.post(
            "/api/v1/documents/upload",
            params={
                "tenant_id": str(tenant.id),
                "uploaded_by": str(user.id),
                "knowledge_base_id": str(knowledge_base_id),
            },
            files={
                "file": (
                    "member.pdf",
                    b"%PDF-1.4 test",
                    "application/pdf",
                )
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 403
    assert response.json()["detail"] == "Admin permission required"


@pytest.mark.asyncio
async def test_admin_can_upload_document():
    async with AsyncSessionLocal() as session:
        tenant = await create_tenant(session)

        user, token = await create_user_and_token(
            session,
            f"admin-upload-{uuid4().hex[:8]}@example.com",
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
        response = await client.post(
            "/api/v1/documents/upload",
            params={
                "tenant_id": str(tenant.id),
                "uploaded_by": str(user.id),
                "knowledge_base_id": str(knowledge_base_id),
            },
            files={
                "file": (
                    "admin.pdf",
                    b"%PDF-1.4 test",
                    "application/pdf",
                )
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 201

    data = response.json()

    assert data["tenant_id"] == str(tenant.id)
    assert data["knowledge_base_id"] == str(knowledge_base_id)
    assert data["uploaded_by"] == str(user.id)
    assert data["filename"] == "admin.pdf"


@pytest.mark.asyncio
async def test_non_member_cannot_access_documents():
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
            "/api/v1/documents",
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

