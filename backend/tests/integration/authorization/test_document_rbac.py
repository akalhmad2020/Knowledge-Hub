from uuid import uuid4

import fitz
import pytest
from httpx import ASGITransport, AsyncClient

from app.infrastructure.database.session import AsyncSessionLocal
from app.infrastructure.storage.local_storage import LocalStorage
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

# =========================================================
# FIXTURES
# =========================================================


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
        name=f"Processing RBAC Tenant {uuid4().hex[:8]}",
        slug=f"processing-rbac-{uuid4().hex[:12]}",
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
        name=f"Processing KB {uuid4().hex[:8]}",
        description="Document processing RBAC test KB",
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
    """
    Create a real PDF file and a matching Document record.

    The document-processing integration tests execute the real
    storage layer, so the storage_key must point to an actual
    PDF file.
    """

    document_id = uuid4()

    # ---------------------------------------------------------
    # Create a real PDF document.
    # ---------------------------------------------------------

    pdf = fitz.open()

    try:
        page = pdf.new_page()

        page.insert_text(
            (72, 72),
            (
                "KnowledgeHub document processing RBAC test. "
                "This is a real PDF document used by the "
                "integration test."
            ),
        )

        file_content = pdf.tobytes()

    finally:
        pdf.close()

    # ---------------------------------------------------------
    # Store the PDF using production LocalStorage.
    # ---------------------------------------------------------

    storage = LocalStorage()

    storage_key = await storage.save(
        file_content=file_content,
        tenant_id=tenant_id,
        knowledge_base_id=knowledge_base_id,
        document_id=document_id,
        extension=".pdf",
    )

    # ---------------------------------------------------------
    # Create the database document.
    # ---------------------------------------------------------

    document = Document(
        id=document_id,
        tenant_id=tenant_id,
        knowledge_base_id=knowledge_base_id,
        uploaded_by=uploaded_by,
        filename="processing-rbac.pdf",
        storage_key=storage_key,
        content_type="application/pdf",
        file_size=len(file_content),
        status=DocumentStatus.READY,
        error_message=None,
    )

    session.add(document)
    await session.flush()

    return document


async def create_job(
    session,
    document_id,
    tenant_id,
) -> DocumentProcessingJob:
    job = DocumentProcessingJob(
        id=uuid4(),
        document_id=document_id,
        tenant_id=tenant_id,
        status=DocumentProcessingStatus.PENDING,
        attempts=0,
    )

    session.add(job)
    await session.flush()

    return job


async def create_test_environment(
    session,
    role: MembershipRole,
):
    tenant = await create_tenant(session)

    user, token = await create_user_and_token(
        session,
        f"{role.value}-{uuid4().hex[:8]}@example.com",
    )

    await create_membership(
        session,
        tenant.id,
        user.id,
        role,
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

    await session.commit()

    return tenant, user, token, document


# =========================================================
# MEMBER - READ JOBS
# =========================================================


@pytest.mark.asyncio
async def test_member_can_list_processing_jobs():
    async with AsyncSessionLocal() as session:
        tenant, user, token, document = (
            await create_test_environment(
                session,
                MembershipRole.MEMBER,
            )
        )

        await create_job(
            session,
            document.id,
            tenant.id,
        )

        await session.commit()

        tenant_id = tenant.id
        document_id = document.id

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.get(
            f"/api/v1/document-processing/documents/"
            f"{document_id}/jobs",
            params={
                "tenant_id": str(tenant_id),
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 1
    assert data[0]["document_id"] == str(document_id)
    assert data[0]["tenant_id"] == str(tenant_id)


# =========================================================
# MEMBER - READ LATEST JOB
# =========================================================


@pytest.mark.asyncio
async def test_member_can_get_latest_processing_job():
    async with AsyncSessionLocal() as session:
        tenant, user, token, document = (
            await create_test_environment(
                session,
                MembershipRole.MEMBER,
            )
        )

        job = await create_job(
            session,
            document.id,
            tenant.id,
        )

        await session.commit()

        tenant_id = tenant.id
        document_id = document.id
        job_id = job.id

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.get(
            f"/api/v1/document-processing/documents/"
            f"{document_id}/jobs/latest",
            params={
                "tenant_id": str(tenant_id),
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == str(job_id)
    assert data["document_id"] == str(document_id)


# =========================================================
# MEMBER - CANNOT CREATE
# =========================================================


@pytest.mark.asyncio
async def test_member_cannot_create_processing_job():
    async with AsyncSessionLocal() as session:
        tenant, user, token, document = (
            await create_test_environment(
                session,
                MembershipRole.MEMBER,
            )
        )

        tenant_id = tenant.id
        document_id = document.id

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.post(
            f"/api/v1/document-processing/documents/"
            f"{document_id}/jobs",
            params={
                "tenant_id": str(tenant_id),
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 403
    assert response.json()["detail"] == "Admin permission required"


# =========================================================
# MEMBER - CANNOT PROCESS
# =========================================================


@pytest.mark.asyncio
async def test_member_cannot_process_job():
    async with AsyncSessionLocal() as session:
        tenant, user, token, document = (
            await create_test_environment(
                session,
                MembershipRole.MEMBER,
            )
        )

        job = await create_job(
            session,
            document.id,
            tenant.id,
        )

        await session.commit()

        tenant_id = tenant.id
        job_id = job.id

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.post(
            f"/api/v1/document-processing/jobs/"
            f"{job_id}/process",
            params={
                "tenant_id": str(tenant_id),
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 403
    assert response.json()["detail"] == "Admin permission required"


# =========================================================
# ADMIN - CREATE
# =========================================================


@pytest.mark.asyncio
async def test_admin_can_create_processing_job():
    async with AsyncSessionLocal() as session:
        tenant, user, token, document = (
            await create_test_environment(
                session,
                MembershipRole.ADMIN,
            )
        )

        tenant_id = tenant.id
        document_id = document.id

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.post(
            f"/api/v1/document-processing/documents/"
            f"{document_id}/jobs",
            params={
                "tenant_id": str(tenant_id),
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 201

    data = response.json()

    assert data["document_id"] == str(document_id)
    assert data["tenant_id"] == str(tenant_id)
    assert data["status"] == "pending"
    assert data["attempts"] == 0


# =========================================================
# ADMIN - PROCESS
# =========================================================


@pytest.mark.asyncio
async def test_admin_can_process_job(monkeypatch):
    """
    RBAC integration test.

    The authorization layer and DocumentProcessingService are
    exercised normally, but the actual document-processing
    pipeline is mocked.

    This test is not responsible for testing:

        PDF extraction
        chunking
        embeddings
        PostgreSQL chunks
        Qdrant

    Those concerns belong to DocumentProcessor integration tests.
    """

    async def fake_process_document(
        self,
        *,
        document_id,
        tenant_id,
    ) -> None:
        return None

    monkeypatch.setattr(
        DocumentProcessor,
        "process_document",
        fake_process_document,
    )

    async with AsyncSessionLocal() as session:
        tenant, user, token, document = (
            await create_test_environment(
                session,
                MembershipRole.ADMIN,
            )
        )

        job = await create_job(
            session,
            document.id,
            tenant.id,
        )

        await session.commit()

        tenant_id = tenant.id
        document_id = document.id
        job_id = job.id

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.post(
            f"/api/v1/document-processing/jobs/"
            f"{job_id}/process",
            params={
                "tenant_id": str(tenant_id),
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == str(job_id)
    assert data["document_id"] == str(document_id)
    assert data["tenant_id"] == str(tenant_id)
    assert data["status"] == "completed"
    assert data["attempts"] == 1
    assert data["error_message"] is None
    assert data["started_at"] is not None
    assert data["completed_at"] is not None


# =========================================================
# OWNER - CREATE
# =========================================================


@pytest.mark.asyncio
async def test_owner_can_create_processing_job():
    async with AsyncSessionLocal() as session:
        tenant, user, token, document = (
            await create_test_environment(
                session,
                MembershipRole.OWNER,
            )
        )

        tenant_id = tenant.id
        document_id = document.id

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.post(
            f"/api/v1/document-processing/documents/"
            f"{document_id}/jobs",
            params={
                "tenant_id": str(tenant_id),
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 201


# =========================================================
# OWNER - PROCESS
# =========================================================


@pytest.mark.asyncio
async def test_owner_can_process_job(monkeypatch):
    """
    RBAC integration test.

    The actual DocumentProcessor pipeline is mocked so that
    this test verifies authorization and job orchestration
    without depending on PDF/vector infrastructure.
    """

    async def fake_process_document(
        self,
        *,
        document_id,
        tenant_id,
    ) -> None:
        return None

    monkeypatch.setattr(
        DocumentProcessor,
        "process_document",
        fake_process_document,
    )

    async with AsyncSessionLocal() as session:
        tenant, user, token, document = (
            await create_test_environment(
                session,
                MembershipRole.OWNER,
            )
        )

        job = await create_job(
            session,
            document.id,
            tenant.id,
        )

        await session.commit()

        tenant_id = tenant.id
        document_id = document.id
        job_id = job.id

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.post(
            f"/api/v1/document-processing/jobs/"
            f"{job_id}/process",
            params={
                "tenant_id": str(tenant_id),
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == str(job_id)
    assert data["document_id"] == str(document_id)
    assert data["tenant_id"] == str(tenant_id)
    assert data["status"] == "completed"
    assert data["attempts"] == 1
    assert data["error_message"] is None
    assert data["started_at"] is not None
    assert data["completed_at"] is not None


# =========================================================
# OUTSIDER
# =========================================================


@pytest.mark.asyncio
async def test_non_member_cannot_access_processing_jobs():
    async with AsyncSessionLocal() as session:
        tenant = await create_tenant(session)

        user, token = await create_user_and_token(
            session,
            f"outsider-{uuid4().hex[:8]}@example.com",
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

        await create_job(
            session,
            document.id,
            tenant.id,
        )

        await session.commit()

        tenant_id = tenant.id
        document_id = document.id

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.get(
            f"/api/v1/document-processing/documents/"
            f"{document_id}/jobs",
            params={
                "tenant_id": str(tenant_id),
            },
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "User is not a member of this tenant"
    )


# =========================================================
# CROSS-TENANT ADMIN
# =========================================================


@pytest.mark.asyncio
async def test_admin_from_another_tenant_cannot_access_processing_job():
    async with AsyncSessionLocal() as session:
        tenant_1, _, _, document = (
            await create_test_environment(
                session,
                MembershipRole.ADMIN,
            )
        )

        job = await create_job(
            session,
            document.id,
            tenant_1.id,
        )

        tenant_2 = await create_tenant(session)

        user_2, token_2 = await create_user_and_token(
            session,
            f"other-admin-{uuid4().hex[:8]}@example.com",
        )

        await create_membership(
            session,
            tenant_2.id,
            user_2.id,
            MembershipRole.ADMIN,
        )

        await session.commit()

        tenant_1_id = tenant_1.id
        job_id = job.id

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.post(
            f"/api/v1/document-processing/jobs/"
            f"{job_id}/process",
            params={
                "tenant_id": str(tenant_1_id),
            },
            headers={
                "Authorization": f"Bearer {token_2}",
            },
        )

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "User is not a member of this tenant"
    )