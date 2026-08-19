from uuid import uuid4

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from app.infrastructure.database.session import AsyncSessionLocal
from app.infrastructure.queue.client import create_queue_pool
from app.infrastructure.storage.local_storage import LocalStorage
from app.modules.document_processing.enums import DocumentProcessingStatus
from app.modules.document_processing.models import DocumentProcessingJob
from app.modules.documents.models import Document, DocumentStatus
from app.modules.knowledge_bases.models import KnowledgeBase
from app.modules.tenants.models import Tenant, TenantStatus
from app.modules.users.models import User


def create_test_pdf() -> bytes:
    """
    Create a small valid PDF for integration testing.
    """

    from io import BytesIO

    buffer = BytesIO()

    pdf = canvas.Canvas(
        buffer,
        pagesize=letter,
    )

    pdf.setTitle(
        "KnowledgeHub Queue Test"
    )

    pdf.drawString(
        72,
        720,
        "KnowledgeHub Queue Integration Test",
    )

    pdf.drawString(
        72,
        690,
        "This document is used to test the document processing pipeline.",
    )

    pdf.drawString(
        72,
        660,
        "The worker should extract this text, chunk it, and process it.",
    )

    pdf.save()

    return buffer.getvalue()


async def create_document_fixture(session):
    """
    Create a complete document fixture including
    a real PDF stored through LocalStorage.
    """

    tenant = Tenant(
        id=uuid4(),
        name="Queue Test Tenant",
        slug=f"queue-{uuid4().hex[:8]}",
        status=TenantStatus.ACTIVE,
    )

    user = User(
        id=uuid4(),
        email=f"queue-{uuid4().hex[:8]}@example.com",
        password_hash="hashed-password",
        is_active=True,
    )

    knowledge_base = KnowledgeBase(
        id=uuid4(),
        tenant=tenant,
        name="Queue Test KB",
    )

    session.add_all(
        [
            tenant,
            user,
            knowledge_base,
        ]
    )

    await session.flush()

    document_id = uuid4()

    storage = LocalStorage()

    pdf_content = create_test_pdf()

    storage_key = await storage.save(
        file_content=pdf_content,
        tenant_id=tenant.id,
        knowledge_base_id=knowledge_base.id,
        document_id=document_id,
        extension=".pdf",
    )

    document = Document(
        id=document_id,
        tenant_id=tenant.id,
        knowledge_base_id=knowledge_base.id,
        uploaded_by=user.id,
        filename="queue-test.pdf",
        storage_key=storage_key,
        content_type="application/pdf",
        file_size=len(pdf_content),
        status=DocumentStatus.UPLOADED,
    )

    session.add(document)

    await session.flush()

    return tenant, document


async def main() -> None:
    """
    Enqueue a real document-processing job into ARQ.

    The worker must be running separately.

    The PDF is stored using LocalStorage so the worker
    can access the same file through the shared Docker volume.
    """

    async with AsyncSessionLocal() as session:
        tenant, document = await create_document_fixture(
            session
        )

        job = DocumentProcessingJob(
            id=uuid4(),
            document_id=document.id,
            tenant_id=tenant.id,
            status=DocumentProcessingStatus.PENDING,
            attempts=0,
        )

        session.add(job)

        await session.commit()

        print(
            f"[DB] Processing job created: {job.id}"
        )

        print(
            f"[DB] Document ID: {document.id}"
        )

        print(
            f"[DB] Tenant ID: {tenant.id}"
        )

        print(
            f"[STORAGE] Storage key: "
            f"{document.storage_key}"
        )

        storage = LocalStorage()

        exists = await storage.exists(
            document.storage_key
        )

        print(
            f"[STORAGE] File exists: {exists}"
        )

        if not exists:
            raise RuntimeError(
                "Test PDF was not stored correctly"
            )

        pool = await create_queue_pool()

        try:
            arq_job = await pool.enqueue_job(
                "process_document_job",
                str(job.id),
                str(tenant.id),
            )

            if arq_job is None:
                raise RuntimeError(
                    "Failed to enqueue document processing job"
                )

            print(
                f"[ARQ] Document processing job enqueued: "
                f"{arq_job.job_id}"
            )

        finally:
            await pool.aclose()


if __name__ == "__main__":
    import asyncio

    asyncio.run(main())