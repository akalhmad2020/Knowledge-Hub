from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from app.infrastructure.database.session import AsyncSessionLocal
from app.main import app
from app.modules.auth.jwt import create_access_token
from app.modules.document_processing.enums import DocumentProcessingStatus
from app.modules.document_processing.models import DocumentProcessingJob
from app.modules.documents.models import Document, DocumentStatus
from app.modules.documents.processor import DocumentProcessor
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


async def create_tenant(session) -> Tenant:
    tenant = Tenant(
        id=uuid4(),
        name=f"Processing Router Tenant {uuid4().hex[:8]}",
        slug=f"processing-router-{uuid4().hex[:12]}",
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


async def create_document(
    session,
    tenant_id,
    uploaded_by,
) -> Document:
    knowledge_base = KnowledgeBase(
        id=uuid4(),
        tenant_id=tenant_id,
        name=f"Processing KB {uuid4().hex[:8]}",
        description="Document processing router test",
    )

    session.add(knowledge_base)
    await session.flush()

    document = Document(
        id=uuid4(),
        tenant_id=tenant_id,
        knowledge_base_id=knowledge_base.id,
        uploaded_by=uploaded_by,
        filename="processing-test.pdf",
        storage_key=f"documents/{uuid4()}",
        content_type="application/pdf",
        file_size=1024,
        status=DocumentStatus.READY,
    )

    session.add(document)
    await session.flush()

    return document


async def create_job(
    session,
    document_id,
    tenant_id,
    status: DocumentProcessingStatus,
) -> DocumentProcessingJob:
    job = DocumentProcessingJob(
        id=uuid4(),
        document_id=document_id,
        tenant_id=tenant_id,
        status=status,
        attempts=1,
    )

    session.add(job)
    await session.flush()

    return job


# =========================================================
# CREATE JOB
# =========================================================


@pytest.mark.asyncio
async def test_admin_can_create_processing_job():
    async with AsyncSessionLocal() as session:
        tenant = await create_tenant(session)

        user, token = await create_user_and_token(
            session,
            f"admin-create-job-{uuid4().hex[:8]}@example.com",
        )

        await create_membership(
            session,
            tenant.id,
            user.id,
            MembershipRole.ADMIN,
        )

        document = await create_document(
            session,
            tenant.id,
            user.id,
        )

        document_id = document.id

        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.post(
            f"/api/v1/document-processing/documents/{document_id}/jobs",
            params={
                "tenant_id": str(tenant.id),
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 201

    data = response.json()

    assert data["document_id"] == str(document_id)
    assert data["tenant_id"] == str(tenant.id)
    assert data["status"] == DocumentProcessingStatus.PENDING
    assert data["attempts"] == 0


@pytest.mark.asyncio
async def test_member_cannot_create_processing_job():
    async with AsyncSessionLocal() as session:
        tenant = await create_tenant(session)

        user, token = await create_user_and_token(
            session,
            f"member-create-job-{uuid4().hex[:8]}@example.com",
        )

        await create_membership(
            session,
            tenant.id,
            user.id,
            MembershipRole.MEMBER,
        )

        document = await create_document(
            session,
            tenant.id,
            user.id,
        )

        document_id = document.id

        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.post(
            f"/api/v1/document-processing/documents/{document_id}/jobs",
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
async def test_create_processing_job_returns_existing_active_job():
    async with AsyncSessionLocal() as session:
        tenant = await create_tenant(session)

        user, token = await create_user_and_token(
            session,
            f"admin-existing-job-{uuid4().hex[:8]}@example.com",
        )

        await create_membership(
            session,
            tenant.id,
            user.id,
            MembershipRole.ADMIN,
        )

        document = await create_document(
            session,
            tenant.id,
            user.id,
        )

        existing_job = await create_job(
            session,
            document.id,
            tenant.id,
            DocumentProcessingStatus.PENDING,
        )

        existing_job_id = existing_job.id

        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.post(
            f"/api/v1/document-processing/documents/{document.id}/jobs",
            params={
                "tenant_id": str(tenant.id),
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 201
    assert response.json()["id"] == str(existing_job_id)


# =========================================================
# PROCESS JOB
# =========================================================


@pytest.mark.asyncio
async def test_admin_can_process_job(monkeypatch):
    async def mock_process_document(
        self,
        *,
        document_id,
        tenant_id,
    ) -> None:
        return None

    monkeypatch.setattr(
        DocumentProcessor,
        "process_document",
        mock_process_document,
    )

    async with AsyncSessionLocal() as session:
        tenant = await create_tenant(session)

        user, token = await create_user_and_token(
            session,
            f"admin-process-job-{uuid4().hex[:8]}@example.com",
        )

        await create_membership(
            session,
            tenant.id,
            user.id,
            MembershipRole.ADMIN,
        )

        document = await create_document(
            session,
            tenant.id,
            user.id,
        )

        job = await create_job(
            session,
            document.id,
            tenant.id,
            DocumentProcessingStatus.PENDING,
        )

        job_id = job.id

        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.post(
            f"/api/v1/document-processing/jobs/{job_id}/process",
            params={
                "tenant_id": str(tenant.id),
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == str(job_id)
    assert data["tenant_id"] == str(tenant.id)
    assert data["status"] == DocumentProcessingStatus.COMPLETED


@pytest.mark.asyncio
async def test_member_cannot_process_job():
    async with AsyncSessionLocal() as session:
        tenant = await create_tenant(session)

        user, token = await create_user_and_token(
            session,
            f"member-process-job-{uuid4().hex[:8]}@example.com",
        )

        await create_membership(
            session,
            tenant.id,
            user.id,
            MembershipRole.MEMBER,
        )

        document = await create_document(
            session,
            tenant.id,
            user.id,
        )

        job = await create_job(
            session,
            document.id,
            tenant.id,
            DocumentProcessingStatus.PENDING,
        )

        job_id = job.id

        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.post(
            f"/api/v1/document-processing/jobs/{job_id}/process",
            params={
                "tenant_id": str(tenant.id),
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 403
    assert response.json()["detail"] == "Admin permission required"


# =========================================================
# GET LATEST JOB
# =========================================================


@pytest.mark.asyncio
async def test_member_can_get_latest_processing_job():
    async with AsyncSessionLocal() as session:
        tenant = await create_tenant(session)

        user, token = await create_user_and_token(
            session,
            f"member-latest-job-{uuid4().hex[:8]}@example.com",
        )

        await create_membership(
            session,
            tenant.id,
            user.id,
            MembershipRole.MEMBER,
        )

        document = await create_document(
            session,
            tenant.id,
            user.id,
        )

        job = await create_job(
            session,
            document.id,
            tenant.id,
            DocumentProcessingStatus.COMPLETED,
        )

        job_id = job.id

        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.get(
            f"/api/v1/document-processing/documents/{document.id}/jobs/latest",
            params={
                "tenant_id": str(tenant.id),
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 200
    assert response.json()["id"] == str(job_id)


# =========================================================
# GET ALL JOBS
# =========================================================


@pytest.mark.asyncio
async def test_member_can_get_processing_job_history():
    async with AsyncSessionLocal() as session:
        tenant = await create_tenant(session)

        user, token = await create_user_and_token(
            session,
            f"member-history-{uuid4().hex[:8]}@example.com",
        )

        await create_membership(
            session,
            tenant.id,
            user.id,
            MembershipRole.MEMBER,
        )

        document = await create_document(
            session,
            tenant.id,
            user.id,
        )

        first_job = await create_job(
            session,
            document.id,
            tenant.id,
            DocumentProcessingStatus.FAILED,
        )

        second_job = await create_job(
            session,
            document.id,
            tenant.id,
            DocumentProcessingStatus.COMPLETED,
        )

        first_job_id = first_job.id
        second_job_id = second_job.id

        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.get(
            f"/api/v1/document-processing/documents/{document.id}/jobs",
            params={
                "tenant_id": str(tenant.id),
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 2

    assert {
        data[0]["id"],
        data[1]["id"],
    } == {
        str(first_job_id),
        str(second_job_id),
    }


# =========================================================
# NON-MEMBER
# =========================================================


@pytest.mark.asyncio
async def test_non_member_cannot_access_processing_jobs():
    async with AsyncSessionLocal() as session:
        tenant = await create_tenant(session)

        user, token = await create_user_and_token(
            session,
            f"outsider-processing-{uuid4().hex[:8]}@example.com",
        )

        document = await create_document(
            session,
            tenant.id,
            user.id,
        )

        await create_job(
            session,
            document.id,
            tenant.id,
            DocumentProcessingStatus.COMPLETED,
        )

        await session.commit()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.get(
            f"/api/v1/document-processing/documents/{document.id}/jobs/latest",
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