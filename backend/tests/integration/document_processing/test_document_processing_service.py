
from uuid import uuid4

import pytest

from app.infrastructure.database.session import AsyncSessionLocal
from app.modules.document_processing.enums import DocumentProcessingStatus
from app.modules.document_processing.models import DocumentProcessingJob
from app.modules.document_processing.service import DocumentProcessingService
from app.modules.documents.models import Document, DocumentStatus
from app.modules.knowledge_bases.models import KnowledgeBase
from app.modules.tenants.models import Tenant, TenantStatus
from app.modules.users.models import User


class FakeDocumentProcessor:
    """
    Fake processor used to test the processing service
    without executing the real document pipeline.
    """

    def __init__(
        self,
        *,
        should_fail: bool = False,
    ) -> None:
        self.should_fail = should_fail
        self.calls: list[tuple] = []

    async def process_document(
        self,
        *,
        document_id,
        tenant_id,
    ) -> None:
        self.calls.append(
            (
                document_id,
                tenant_id,
            )
        )

        if self.should_fail:
            raise RuntimeError(
                "Document processing failed"
            )


async def create_document_fixture(
    session,
):
    tenant = Tenant(
        id=uuid4(),
        name="Processing Tenant",
        slug=f"processing-{uuid4().hex[:8]}",
        status=TenantStatus.ACTIVE,
    )

    user = User(
        id=uuid4(),
        email=f"user-{uuid4().hex[:8]}@example.com",
        password_hash="hashed-password",
        is_active=True,
    )

    knowledge_base = KnowledgeBase(
        id=uuid4(),
        tenant=tenant,
        name="Processing KB",
    )

    session.add_all(
        [
            tenant,
            user,
            knowledge_base,
        ]
    )

    await session.flush()

    document = Document(
        id=uuid4(),
        tenant_id=tenant.id,
        knowledge_base_id=knowledge_base.id,
        uploaded_by=user.id,
        filename="document.pdf",
        storage_key=f"documents/{uuid4()}",
        content_type="application/pdf",
        file_size=100,
        status=DocumentStatus.UPLOADED,
    )

    session.add(document)

    await session.flush()

    return tenant, user, knowledge_base, document


# =========================================================
# CREATE JOB
# =========================================================


@pytest.mark.asyncio
async def test_create_job():
    async with AsyncSessionLocal() as session:
        tenant, _, _, document = await create_document_fixture(
            session
        )

        service = DocumentProcessingService(
            session,
            processor=FakeDocumentProcessor(),
        )

        job = await service.create_job(
            document_id=document.id,
            tenant_id=tenant.id,
        )

        assert job is not None
        assert job.document_id == document.id
        assert job.tenant_id == tenant.id
        assert job.status == DocumentProcessingStatus.PENDING
        assert job.attempts == 0


# =========================================================
# CREATE JOB - REUSE PENDING
# =========================================================


@pytest.mark.asyncio
async def test_create_job_returns_existing_pending_job():
    async with AsyncSessionLocal() as session:
        tenant, _, _, document = await create_document_fixture(
            session
        )

        service = DocumentProcessingService(
            session,
            processor=FakeDocumentProcessor(),
        )

        first_job = await service.create_job(
            document_id=document.id,
            tenant_id=tenant.id,
        )

        second_job = await service.create_job(
            document_id=document.id,
            tenant_id=tenant.id,
        )

        assert second_job.id == first_job.id

        jobs = await service.repository.get_by_document(
            document_id=document.id,
            tenant_id=tenant.id,
        )

        assert len(jobs) == 1


# =========================================================
# CREATE JOB - REUSE PROCESSING
# =========================================================


@pytest.mark.asyncio
async def test_create_job_returns_existing_processing_job():
    async with AsyncSessionLocal() as session:
        tenant, _, _, document = await create_document_fixture(
            session
        )

        existing_job = DocumentProcessingJob(
            id=uuid4(),
            document_id=document.id,
            tenant_id=tenant.id,
            status=DocumentProcessingStatus.PROCESSING,
            attempts=1,
        )

        session.add(existing_job)

        await session.commit()

        service = DocumentProcessingService(
            session,
            processor=FakeDocumentProcessor(),
        )

        job = await service.create_job(
            document_id=document.id,
            tenant_id=tenant.id,
        )

        assert job.id == existing_job.id


# =========================================================
# CREATE JOB - NEW AFTER FAILED
# =========================================================


@pytest.mark.asyncio
async def test_create_job_creates_new_job_after_failed_job():
    async with AsyncSessionLocal() as session:
        tenant, _, _, document = await create_document_fixture(
            session
        )

        failed_job = DocumentProcessingJob(
            id=uuid4(),
            document_id=document.id,
            tenant_id=tenant.id,
            status=DocumentProcessingStatus.FAILED,
            attempts=1,
            error_message="Previous failure",
        )

        session.add(failed_job)

        await session.commit()

        service = DocumentProcessingService(
            session,
            processor=FakeDocumentProcessor(),
        )

        new_job = await service.create_job(
            document_id=document.id,
            tenant_id=tenant.id,
        )

        assert new_job.id != failed_job.id
        assert new_job.status == DocumentProcessingStatus.PENDING

        jobs = await service.repository.get_by_document(
            document_id=document.id,
            tenant_id=tenant.id,
        )

        assert len(jobs) == 2


# =========================================================
# PROCESS JOB - SUCCESS
# =========================================================


@pytest.mark.asyncio
async def test_process_job_completes_successfully():
    async with AsyncSessionLocal() as session:
        tenant, _, _, document = await create_document_fixture(
            session
        )

        processor = FakeDocumentProcessor()

        service = DocumentProcessingService(
            session,
            processor=processor,
        )

        job = await service.create_job(
            document_id=document.id,
            tenant_id=tenant.id,
        )

        processed_job = await service.process_job(
            job_id=job.id,
            tenant_id=tenant.id,
        )

        assert processed_job.status == (
            DocumentProcessingStatus.COMPLETED
        )

        assert processed_job.attempts == 1
        assert processed_job.started_at is not None
        assert processed_job.completed_at is not None
        assert processed_job.error_message is None

        assert processor.calls == [
            (
                document.id,
                tenant.id,
            )
        ]


# =========================================================
# PROCESS JOB - FAILED
# =========================================================


@pytest.mark.asyncio
async def test_process_job_marks_job_failed_on_error():
    async with AsyncSessionLocal() as session:
        tenant, _, _, document = await create_document_fixture(
            session
        )

        processor = FakeDocumentProcessor(
            should_fail=True,
        )

        service = DocumentProcessingService(
            session,
            processor=processor,
        )

        job = await service.create_job(
            document_id=document.id,
            tenant_id=tenant.id,
        )

        with pytest.raises(
            RuntimeError,
            match="Document processing failed",
        ):
            await service.process_job(
                job_id=job.id,
                tenant_id=tenant.id,
            )

        failed_job = await service.repository.get_by_id(
            job_id=job.id,
            tenant_id=tenant.id,
        )

        assert failed_job is not None
        assert failed_job.status == (
            DocumentProcessingStatus.FAILED
        )

        assert failed_job.attempts == 1

        assert failed_job.error_message == (
            "Document processing failed"
        )

        assert failed_job.started_at is not None


# =========================================================
# PROCESS JOB - COMPLETED IDEMPOTENCY
# =========================================================


@pytest.mark.asyncio
async def test_process_job_does_not_reprocess_completed_job():
    async with AsyncSessionLocal() as session:
        tenant, _, _, document = await create_document_fixture(
            session
        )

        processor = FakeDocumentProcessor()

        service = DocumentProcessingService(
            session,
            processor=processor,
        )

        job = DocumentProcessingJob(
            id=uuid4(),
            document_id=document.id,
            tenant_id=tenant.id,
            status=DocumentProcessingStatus.COMPLETED,
            attempts=1,
        )

        session.add(job)

        await session.commit()

        result = await service.process_job(
            job_id=job.id,
            tenant_id=tenant.id,
        )

        assert result.id == job.id
        assert result.status == (
            DocumentProcessingStatus.COMPLETED
        )

        assert result.attempts == 1
        assert processor.calls == []


# =========================================================
# TENANT ISOLATION
# =========================================================


@pytest.mark.asyncio
async def test_process_job_cannot_access_other_tenant_job():
    async with AsyncSessionLocal() as session:
        tenant_1, _, _, document = await create_document_fixture(
            session
        )

        tenant_2 = Tenant(
            id=uuid4(),
            name="Other Tenant",
            slug=f"other-{uuid4().hex[:8]}",
            status=TenantStatus.ACTIVE,
        )

        session.add(tenant_2)

        await session.flush()

        processor = FakeDocumentProcessor()

        service = DocumentProcessingService(
            session,
            processor=processor,
        )

        job = await service.create_job(
            document_id=document.id,
            tenant_id=tenant_1.id,
        )

        with pytest.raises(
            ValueError,
            match="Processing job not found",
        ):
            await service.process_job(
                job_id=job.id,
                tenant_id=tenant_2.id,
            )

        assert processor.calls == []

