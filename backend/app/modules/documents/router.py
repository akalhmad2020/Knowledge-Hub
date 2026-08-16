
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import (
    require_tenant_admin,
    require_tenant_member,
)
from app.infrastructure.database.session import get_db_session
from app.modules.documents.schemas import (
    DocumentCreate,
    DocumentResponse,
)
from app.modules.documents.service import DocumentService
from app.modules.memberships.models import Membership

router = APIRouter(
    prefix="/documents",
    tags=["documents"],
)


@router.post(
    "",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_document(
    tenant_id: UUID,
    uploaded_by: UUID,
    data: DocumentCreate,
    membership: Membership = Depends(require_tenant_admin),
    session: AsyncSession = Depends(get_db_session),
) -> DocumentResponse:
    service = DocumentService(session)

    try:
        document = await service.create_document(
            tenant_id=tenant_id,
            knowledge_base_id=data.knowledge_base_id,
            uploaded_by=uploaded_by,
            filename=data.filename,
            storage_key=data.storage_key,
            content_type=data.content_type,
            file_size=data.file_size,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return DocumentResponse.model_validate(document)


@router.get(
    "",
    response_model=list[DocumentResponse],
)
async def get_documents(
    tenant_id: UUID,
    membership: Membership = Depends(require_tenant_member),
    session: AsyncSession = Depends(get_db_session),
) -> list[DocumentResponse]:
    service = DocumentService(session)

    documents = await service.get_documents_by_tenant(
        tenant_id=tenant_id,
    )

    return [
        DocumentResponse.model_validate(document)
        for document in documents
    ]


@router.get(
    "/knowledge-base/{knowledge_base_id}",
    response_model=list[DocumentResponse],
)
async def get_documents_by_knowledge_base(
    knowledge_base_id: UUID,
    tenant_id: UUID,
    membership: Membership = Depends(require_tenant_member),
    session: AsyncSession = Depends(get_db_session),
) -> list[DocumentResponse]:
    service = DocumentService(session)

    try:
        documents = await service.get_documents_by_knowledge_base(
            tenant_id=tenant_id,
            knowledge_base_id=knowledge_base_id,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return [
        DocumentResponse.model_validate(document)
        for document in documents
    ]


@router.post(
    "/{document_id}/extract-text",
)
async def extract_document_text(
    document_id: UUID,
    tenant_id: UUID,
    membership: Membership = Depends(require_tenant_member),
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    service = DocumentService(session)

    try:
        text = await service.extract_document_text(
            tenant_id=tenant_id,
            document_id=document_id,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return {
        "document_id": document_id,
        "text": text,
        "characters": len(text),
    }


@router.get(
    "/{document_id}",
    response_model=DocumentResponse,
)
async def get_document(
    document_id: UUID,
    tenant_id: UUID,
    membership: Membership = Depends(require_tenant_member),
    session: AsyncSession = Depends(get_db_session),
) -> DocumentResponse:
    service = DocumentService(session)

    document = await service.get_document(
        tenant_id=tenant_id,
        document_id=document_id,
    )

    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )

    return DocumentResponse.model_validate(document)


@router.post(
    "/upload",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    tenant_id: UUID,
    uploaded_by: UUID,
    knowledge_base_id: UUID,
    file: UploadFile = File(...),
    membership: Membership = Depends(require_tenant_admin),
    session: AsyncSession = Depends(get_db_session),
) -> DocumentResponse:
    if file.content_type != "application/pdf":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF files are supported",
        )

    file_content = await file.read()

    if not file_content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty",
        )

    service = DocumentService(session)

    try:
        document = await service.upload_document(
            tenant_id=tenant_id,
            knowledge_base_id=knowledge_base_id,
            uploaded_by=uploaded_by,
            filename=file.filename or "document.pdf",
            content_type=file.content_type,
            file_content=file_content,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return DocumentResponse.model_validate(document)
 
