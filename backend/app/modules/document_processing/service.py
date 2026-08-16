from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.document_processing.enums import (
    DocumentProcessingStatus,
)
from app.modules.document_processing.models import (
    DocumentProcessingJob,
)
from app.modules.document_processing.repository import (
    DocumentProcessingJobRepository,
)
from app.modules.documents.processor import (
    DocumentProcessor,
)


class DocumentProcessingService:
    """
    Coordinates document-processing jobs.

    Responsibilities:

        - Create processing jobs
        - Start jobs
        - Track processing attempts
        - Delegate document processing
        - Mark jobs as completed or failed
        - Enforce tenant isolation

    Flow:

        PENDING
           ↓
        PROCESSING
           ↓
        COMPLETED

        or

        PROCESSING
           ↓
        FAILED
    """

    def __init__(
        self,
        session: AsyncSession,
        *,
        processor: DocumentProcessor | None = None,
    ):
        self.session = session

        self.repository = DocumentProcessingJobRepository(
            session
        )

        self.processor = (
            processor
            or DocumentProcessor(session)
        )

    # =========================================================
    # CREATE JOB
    # =========================================================

    async def create_job(
        self,
        *,
        document_id: UUID,
        tenant_id: UUID,
    ) -> DocumentProcessingJob:
        """
        Create a processing job for a document.

        Tenant isolation:
            The job is always created with the provided tenant_id.

        If the document already has an active job
        (PENDING or PROCESSING) within this tenant,
        return that job instead of creating a duplicate.
        """

        # -----------------------------------------------------
        # Check for existing active job
        # -----------------------------------------------------

        latest_job = (
            await self.repository.get_latest_by_document(
                document_id=document_id,
                tenant_id=tenant_id,
            )
        )

        if latest_job is not None:
            if latest_job.status in {
                DocumentProcessingStatus.PENDING,
                DocumentProcessingStatus.PROCESSING,
            }:
                return latest_job

        # -----------------------------------------------------
        # Create new job
        # -----------------------------------------------------

        job = DocumentProcessingJob(
            id=uuid4(),
            document_id=document_id,
            tenant_id=tenant_id,
            status=DocumentProcessingStatus.PENDING,
            attempts=0,
            error_message=None,
        )

        job = await self.repository.create(job)

        await self.session.commit()

        return job

    # =========================================================
    # PROCESS JOB
    # =========================================================

    async def process_job(
        self,
        *,
        job_id: UUID,
        tenant_id: UUID,
    ) -> DocumentProcessingJob:
        """
        Execute a processing job.

        Tenant isolation:
            The job is always fetched using both job_id
            and tenant_id.

        The underlying DocumentProcessor also receives
        tenant_id, ensuring that the document itself belongs
        to the same tenant.
        """

        # -----------------------------------------------------
        # Get job within tenant
        # -----------------------------------------------------

        job = await self.repository.get_by_id(
            job_id=job_id,
            tenant_id=tenant_id,
        )

        if job is None:
            raise ValueError(
                "Processing job not found"
            )

        # -----------------------------------------------------
        # Idempotency
        # -----------------------------------------------------

        if (
            job.status
            == DocumentProcessingStatus.COMPLETED
        ):
            return job

        # -----------------------------------------------------
        # Prevent duplicate processing
        # -----------------------------------------------------

        if (
            job.status
            == DocumentProcessingStatus.PROCESSING
        ):
            return job

        # -----------------------------------------------------
        # Increment attempts
        # -----------------------------------------------------

        job = await self.repository.increment_attempts(
            job_id=job.id,
            tenant_id=tenant_id,
        )

        if job is None:
            raise ValueError(
                "Processing job not found"
            )

        # -----------------------------------------------------
        # Mark PROCESSING
        # -----------------------------------------------------

        job = await self.repository.update_status(
            job_id=job.id,
            tenant_id=tenant_id,
            status=DocumentProcessingStatus.PROCESSING,
            error_message=None,
        )

        if job is None:
            raise ValueError(
                "Processing job not found"
            )

        job.started_at = datetime.now(UTC)

        await self.session.commit()

        try:
            # -------------------------------------------------
            # Execute document pipeline
            # -------------------------------------------------

            await self.processor.process_document(
                document_id=job.document_id,
                tenant_id=tenant_id,
            )

            # -------------------------------------------------
            # Mark COMPLETED
            # -------------------------------------------------

            job = await self.repository.update_status(
                job_id=job.id,
                tenant_id=tenant_id,
                status=DocumentProcessingStatus.COMPLETED,
                error_message=None,
            )

            if job is None:
                raise ValueError(
                    "Processing job disappeared"
                )

            job.completed_at = datetime.now(UTC)

            await self.session.commit()

            return job

        except Exception as exc:
            # -------------------------------------------------
            # Rollback failed transaction
            # -------------------------------------------------

            await self.session.rollback()

            # -------------------------------------------------
            # Mark FAILED
            # -------------------------------------------------

            job = await self.repository.update_status(
                job_id=job_id,
                tenant_id=tenant_id,
                status=DocumentProcessingStatus.FAILED,
                error_message=str(exc),
            )

            if job is None:
                raise ValueError(
                    "Processing job not found"
                )

            await self.session.commit()

            raise