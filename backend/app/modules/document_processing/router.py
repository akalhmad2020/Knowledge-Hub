from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.session import get_db_session
from app.modules.document_processing.service import (
    DocumentProcessingService,
)

router = APIRouter(
    prefix="/document-processing",
    tags=["document-processing"],
)


def _job_response(job):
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
    session: AsyncSession = Depends(get_db_session),
):
    """
    Create a processing job for a document.

    If the document already has an active PENDING or
    PROCESSING job, the existing job is returned.
    """

    service = DocumentProcessingService(session)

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
    session: AsyncSession = Depends(get_db_session),
):
    """
    Execute a document processing job.

    The job is resolved using both job_id and tenant_id,
    preventing cross-tenant access.
    """

    service = DocumentProcessingService(session)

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
            detail=str(exc),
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
    session: AsyncSession = Depends(get_db_session),
):
    """
    Get the latest processing job for a document.

    Tenant isolation is enforced directly by the repository.
    """

    service = DocumentProcessingService(session)

    job = await service.repository.get_latest_by_document(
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
    session: AsyncSession = Depends(get_db_session),
):
    """
    Get all processing jobs for a document.

    Jobs are returned from newest to oldest.
    """

    service = DocumentProcessingService(session)

    jobs = await service.repository.get_by_document(
        document_id=document_id,
        tenant_id=tenant_id,
    )

    return [
        _job_response(job)
        for job in jobs
    ]