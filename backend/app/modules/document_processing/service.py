from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError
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
from app.modules.documents.repository import (
    DocumentRepository,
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
        - Retrieve processing history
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
    ) -> None:
        self.session = session

        self.repository = DocumentProcessingJobRepository(session)

        self.document_repository = DocumentRepository(session)

        self.processor = processor or DocumentProcessor(session)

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

            The document must belong to the specified tenant.

        Soft-deleted documents cannot be processed.

        If the document already has an active job
        (PENDING or PROCESSING) within this tenant,
        return that job instead of creating a duplicate.

        Concurrency safety:

            The active-job lookup is only an optimization.

            The database partial unique index is the actual
            concurrency boundary. If two transactions attempt
            to create an active job simultaneously, PostgreSQL
            rejects the duplicate INSERT.

            In that case, the failed transaction is rolled back
            and the already-existing active job is returned.
        """

        # -----------------------------------------------------
        # 1. Verify document exists and belongs to tenant
        # -----------------------------------------------------

        document = await self.document_repository.get_by_id(
            document_id=document_id,
            tenant_id=tenant_id,
        )

        if document is None:
            raise ValueError("Document not found")

        # -----------------------------------------------------
        # 2. Fast path:
        #
        #    If an active job already exists, return it.
        #
        #    This avoids an unnecessary INSERT during normal
        #    non-concurrent requests.
        # -----------------------------------------------------

        active_job = await self.repository.get_active_by_document(
            document_id=document_id,
            tenant_id=tenant_id,
        )

        if active_job is not None:
            return active_job

        # -----------------------------------------------------
        # 3. Create a new PENDING job.
        #
        #    The database partial unique index guarantees that
        #    only one PENDING/PROCESSING job can exist for the
        #    same document.
        # -----------------------------------------------------

        job = DocumentProcessingJob(
            id=uuid4(),
            document_id=document_id,
            tenant_id=tenant_id,
            status=DocumentProcessingStatus.PENDING,
            attempts=0,
            error_message=None,
        )

        try:
            job = await self.repository.create(job)

            await self.session.commit()

            return job

        except IntegrityError:
            # -------------------------------------------------
            # 4. Another transaction won the race.
            #
            #    The failed INSERT leaves this transaction in
            #    an aborted state, so rollback is mandatory
            #    before executing another query.
            # -------------------------------------------------

            await self.session.rollback()

            # -------------------------------------------------
            # 5. Re-read the active job created by the other
            #    transaction.
            # -------------------------------------------------

            active_job = await self.repository.get_active_by_document(
                document_id=document_id,
                tenant_id=tenant_id,
            )

            if active_job is not None:
                return active_job

            # -------------------------------------------------
            # 6. If no active job exists, this IntegrityError
            #    was caused by something other than the active
            #    processing-job uniqueness constraint.
            #
            #    Do not hide unexpected database errors.
            # -------------------------------------------------

            raise

    # =========================================================
    # GET JOB BY ID
    # =========================================================

    async def get_job(
        self,
        *,
        job_id: UUID,
        tenant_id: UUID,
    ) -> DocumentProcessingJob | None:
        """
        Get a processing job by ID.

        Tenant isolation is enforced by the repository.
        """

        return await self.repository.get_by_id(
            job_id=job_id,
            tenant_id=tenant_id,
        )

    # =========================================================
    # GET JOBS BY DOCUMENT
    # =========================================================

    async def get_jobs_by_document(
        self,
        *,
        document_id: UUID,
        tenant_id: UUID,
    ) -> list[DocumentProcessingJob]:
        """
        Get all processing jobs for a document.

        Tenant isolation is enforced by the repository.

        Results are returned from newest to oldest.
        """

        document = await self.document_repository.get_by_id(
            document_id=document_id,
            tenant_id=tenant_id,
        )

        if document is None:
            return []

        return await self.repository.get_by_document(
            document_id=document_id,
            tenant_id=tenant_id,
        )

    # =========================================================
    # GET LATEST JOB
    # =========================================================

    async def get_latest_job(
        self,
        *,
        document_id: UUID,
        tenant_id: UUID,
    ) -> DocumentProcessingJob | None:
        """
        Get the latest processing job for a document.

        Tenant isolation is enforced by both the document
        lookup and the job repository.
        """

        document = await self.document_repository.get_by_id(
            document_id=document_id,
            tenant_id=tenant_id,
        )

        if document is None:
            return None

        return await self.repository.get_latest_by_document(
            document_id=document_id,
            tenant_id=tenant_id,
        )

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

        Idempotency:

            COMPLETED jobs are returned immediately.

        Concurrency safety:

            PENDING/FAILED jobs are atomically claimed by the
            repository before processing starts.

            If another worker already claimed the job, this
            method returns the current job without processing
            it again.

        Retry behavior:

            FAILED jobs can be claimed again.

        The original processing exception is re-raised after
        the job has been persisted as FAILED.
        """

        # -----------------------------------------------------
        # 1. Get job within tenant
        # -----------------------------------------------------

        job = await self.repository.get_by_id(
            job_id=job_id,
            tenant_id=tenant_id,
        )

        if job is None:
            raise ValueError("Processing job not found")

        # -----------------------------------------------------
        # 2. Idempotency
        # -----------------------------------------------------

        if job.status == DocumentProcessingStatus.COMPLETED:
            return job

        # -----------------------------------------------------
        # 3. Already being processed
        # -----------------------------------------------------

        if job.status == DocumentProcessingStatus.PROCESSING:
            return job

        # -----------------------------------------------------
        # 4. Atomically claim the job
        #
        #    This is the concurrency boundary.
        # -----------------------------------------------------

        claimed_job = await self.repository.claim_for_processing(
            job_id=job.id,
            tenant_id=tenant_id,
        )

        if claimed_job is None:
            # Another worker may have claimed the job between
            # the initial read and the atomic UPDATE.
            #
            # Re-read the job and return its current state.

            current_job = await self.repository.get_by_id(
                job_id=job.id,
                tenant_id=tenant_id,
            )

            if current_job is None:
                raise ValueError("Processing job not found")

            return current_job

        job = claimed_job

        # -----------------------------------------------------
        # 5. Commit PROCESSING state
        #
        #    Make the claim durable before expensive work starts.
        # -----------------------------------------------------

        await self.session.commit()

        try:
            # -------------------------------------------------
            # 6. Execute document pipeline
            # -------------------------------------------------

            await self.processor.process_document(
                document_id=job.document_id,
                tenant_id=tenant_id,
            )

            # -------------------------------------------------
            # 7. Mark COMPLETED
            # -------------------------------------------------

            job = await self.repository.update_status(
                job_id=job.id,
                tenant_id=tenant_id,
                status=DocumentProcessingStatus.COMPLETED,
                error_message=None,
            )

            if job is None:
                raise ValueError("Processing job disappeared")

            job.completed_at = datetime.now(UTC)

            await self.session.commit()

            return job

        except Exception as exc:
            # -------------------------------------------------
            # 8. Rollback failed transaction
            # -------------------------------------------------

            await self.session.rollback()

            # -------------------------------------------------
            # 9. Mark FAILED
            # -------------------------------------------------

            job = await self.repository.update_status(
                job_id=job_id,
                tenant_id=tenant_id,
                status=DocumentProcessingStatus.FAILED,
                error_message=str(exc),
            )

            if job is None:
                raise ValueError("Processing job not found") from exc

            await self.session.commit()

            # -------------------------------------------------
            # 10. Preserve original exception
            # -------------------------------------------------

            raise
