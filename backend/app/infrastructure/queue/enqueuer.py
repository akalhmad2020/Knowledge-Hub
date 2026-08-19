from uuid import UUID

from app.infrastructure.queue.client import create_queue_pool


class DocumentProcessingQueue:
    """
    Enqueues document-processing jobs into ARQ.
    """

    async def enqueue(
        self,
        *,
        job_id: UUID,
        tenant_id: UUID,
    ) -> str:
        pool = await create_queue_pool()

        try:
            job = await pool.enqueue_job(
                "process_document_job",
                str(job_id),
                str(tenant_id),
            )

            if job is None:
                raise RuntimeError("Failed to enqueue document processing job")

            return job.job_id

        finally:
            await pool.aclose()
