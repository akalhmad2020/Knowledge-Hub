from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import (
    require_tenant_admin,
    require_tenant_member,
)
from app.infrastructure.database.session import get_db_session
from app.infrastructure.queue.enqueuer import (
    DocumentProcessingQueue,
)
from app.modules.document_processing.service import (
    DocumentProcessingService,
)
from app.modules.memberships.models import Membership

router = APIRouter(
    prefix="/document-processing",
    tags=["document-processing"],
)


def _job_response(job) -> dict:
    """
    Convert a DocumentProcessingJob into an API response.
    """

    return {
        "id": job.id,
        "document_id": job.document_id,
        "tenant_id": job.tenant_id,
        "status": job.status,
        "attempts": job.attempts,
        "error_message": job.error_message,
        "started_at": job.started_at,
        "completed_at": job.completed_at,
        "created_at": job.created_at,
        "updated_at": job.updated_at,
    }


def _service(
    session: AsyncSession,
) -> DocumentProcessingService:
    """
    Create the document processing service.
    """

    return DocumentProcessingService(session)


# =========================================================
# CREATE PROCESSING JOB
# =========================================================


@router.post(
    "/documents/{document_id}/jobs",
    status_code=status.HTTP_201_CREATED,
)
async def create_processing_job(
    document_id: UUID,
    tenant_id: UUID,
    current_membership: Membership = Depends(
        require_tenant_admin,
    ),
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    """
    Create and enqueue a document-processing job.

    Requires ADMIN or OWNER permissions.

    If the document already has an active PENDING or
    PROCESSING job, the existing job is returned.

    The job is then submitted to ARQ for asynchronous
    processing.
    """

    if current_membership.tenant_id != tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot access document processing for another tenant",
        )

    service = _service(session)

    try:
        job = await service.create_job(
            document_id=document_id,
            tenant_id=tenant_id,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    queue = DocumentProcessingQueue()

    try:
        await queue.enqueue(
            job_id=job.id,
            tenant_id=tenant_id,
        )

    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Document processing queue is unavailable",
        ) from exc

    return _job_response(job)


# =========================================================
# PROCESS JOB
# =========================================================


@router.post(
    "/jobs/{job_id}/process",
)
async def process_job(
    job_id: UUID,
    tenant_id: UUID,
    current_membership: Membership = Depends(
        require_tenant_admin,
    ),
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    """
    Execute a document processing job synchronously.

    Requires ADMIN or OWNER permissions.

    The job is resolved using both job_id and tenant_id,
    preventing cross-tenant access.
    """

    if current_membership.tenant_id != tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot process jobs from another tenant",
        )

    service = _service(session)

    try:
        job = await service.process_job(
            job_id=job_id,
            tenant_id=tenant_id,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Document processing failed",
        ) from exc

    return _job_response(job)


# =========================================================
# GET LATEST JOB
# =========================================================


@router.get(
    "/documents/{document_id}/jobs/latest",
)
async def get_latest_processing_job(
    document_id: UUID,
    tenant_id: UUID,
    current_membership: Membership = Depends(
        require_tenant_member,
    ),
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    """
    Get the latest processing job for a document.

    Requires membership in the tenant.

    Tenant isolation is enforced by both the dependency
    and the service/repository.
    """

    if current_membership.tenant_id != tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot access document processing for another tenant",
        )

    service = _service(session)

    job = await service.get_latest_job(
        document_id=document_id,
        tenant_id=tenant_id,
    )

    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Processing job not found",
        )

    return _job_response(job)


# =========================================================
# GET ALL JOBS FOR DOCUMENT
# =========================================================


@router.get(
    "/documents/{document_id}/jobs",
)
async def get_document_processing_jobs(
    document_id: UUID,
    tenant_id: UUID,
    current_membership: Membership = Depends(
        require_tenant_member,
    ),
    session: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    """
    Get all processing jobs for a document.

    Requires membership in the tenant.

    Jobs are returned from newest to oldest.
    """

    if current_membership.tenant_id != tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot access document processing for another tenant",
        )

    service = _service(session)

    jobs = await service.get_jobs_by_document(
        document_id=document_id,
        tenant_id=tenant_id,
    )

    return [_job_response(job) for job in jobs]
