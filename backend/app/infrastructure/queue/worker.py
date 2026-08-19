from uuid import UUID

from arq.connections import RedisSettings

from app.core.config import get_settings
from app.infrastructure.database.session import AsyncSessionLocal
from app.modules.document_processing.service import (
    DocumentProcessingService,
)


async def process_document_job(
    ctx,
    job_id: str,
    tenant_id: str,
) -> str:
    """
    Process a document-processing job through ARQ.

    ARQ passes job arguments as serialized values,
    therefore job_id and tenant_id are received as strings
    and converted back to UUID objects here.
    """

    del ctx

    job_uuid = UUID(job_id)
    tenant_uuid = UUID(tenant_id)

    async with AsyncSessionLocal() as session:
        service = DocumentProcessingService(
            session,
        )

        await service.process_job(
            job_id=job_uuid,
            tenant_id=tenant_uuid,
        )

    return job_id


settings = get_settings()


class WorkerSettings:
    functions = [
        process_document_job,
    ]

    redis_settings = RedisSettings.from_dsn(
        settings.redis_url,
    )

    job_timeout = 300
    max_tries = 1
