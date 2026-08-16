from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.document_processing.enums import (
    DocumentProcessingStatus,
)
from app.modules.document_processing.models import (
    DocumentProcessingJob,
)


class DocumentProcessingJobRepository:
    """
    Repository for document processing jobs.

    Responsibilities:

        - Create processing jobs
        - Fetch jobs
        - Fetch jobs by document
        - Fetch latest job
        - Update job status
        - Increment processing attempts
        - Store processing errors

    All operations are tenant-aware to preserve
    multi-tenant data isolation.
    """

    def __init__(
        self,
        session: AsyncSession,
    ):
        self.session = session

    # =========================================================
    # CREATE
    # =========================================================

    async def create(
        self,
        job: DocumentProcessingJob,
    ) -> DocumentProcessingJob:
        """
        Create a new document processing job.

        Tenant isolation is guaranteed by the job itself,
        which must contain a valid tenant_id.
        """

        self.session.add(job)

        await self.session.flush()

        return job

    # =========================================================
    # GET BY ID
    # =========================================================

    async def get_by_id(
        self,
        *,
        job_id: UUID,
        tenant_id: UUID,
    ) -> DocumentProcessingJob | None:
        """
        Get a processing job by ID within a tenant.
        """

        result = await self.session.execute(
            select(DocumentProcessingJob).where(
                DocumentProcessingJob.id == job_id,
                DocumentProcessingJob.tenant_id == tenant_id,
            )
        )

        return result.scalar_one_or_none()

    # =========================================================
    # GET BY DOCUMENT
    # =========================================================

    async def get_by_document(
        self,
        *,
        document_id: UUID,
        tenant_id: UUID,
    ) -> list[DocumentProcessingJob]:
        """
        Get all processing jobs belonging to a document
        within a tenant.

        Results are ordered from newest to oldest.
        """

        result = await self.session.execute(
            select(DocumentProcessingJob)
            .where(
                DocumentProcessingJob.document_id == document_id,
                DocumentProcessingJob.tenant_id == tenant_id,
            )
            .order_by(
                DocumentProcessingJob.created_at.desc()
            )
        )

        return list(
            result.scalars().all()
        )

    # =========================================================
    # GET LATEST JOB
    # =========================================================

    async def get_latest_by_document(
        self,
        *,
        document_id: UUID,
        tenant_id: UUID,
    ) -> DocumentProcessingJob | None:
        """
        Get the latest processing job for a document
        within a tenant.
        """

        result = await self.session.execute(
            select(DocumentProcessingJob)
            .where(
                DocumentProcessingJob.document_id == document_id,
                DocumentProcessingJob.tenant_id == tenant_id,
            )
            .order_by(
                DocumentProcessingJob.created_at.desc()
            )
            .limit(1)
        )

        return result.scalar_one_or_none()

    # =========================================================
    # UPDATE STATUS
    # =========================================================

    async def update_status(
        self,
        *,
        job_id: UUID,
        tenant_id: UUID,
        status: DocumentProcessingStatus,
        error_message: str | None = None,
    ) -> DocumentProcessingJob | None:
        """
        Update processing job status.

        The job must belong to the specified tenant.
        """

        result = await self.session.execute(
            select(DocumentProcessingJob).where(
                DocumentProcessingJob.id == job_id,
                DocumentProcessingJob.tenant_id == tenant_id,
            )
        )

        job = result.scalar_one_or_none()

        if job is None:
            return None

        job.status = status
        job.error_message = error_message

        await self.session.flush()

        return job

    # =========================================================
    # INCREMENT ATTEMPTS
    # =========================================================

    async def increment_attempts(
        self,
        *,
        job_id: UUID,
        tenant_id: UUID,
    ) -> DocumentProcessingJob | None:
        """
        Increment processing attempts.

        The job must belong to the specified tenant.
        """

        result = await self.session.execute(
            select(DocumentProcessingJob).where(
                DocumentProcessingJob.id == job_id,
                DocumentProcessingJob.tenant_id == tenant_id,
            )
        )

        job = result.scalar_one_or_none()

        if job is None:
            return None

        job.attempts += 1

        await self.session.flush()

        return job