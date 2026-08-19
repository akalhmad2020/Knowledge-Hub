from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import require_tenant_member
from app.infrastructure.database.session import get_db_session
from app.modules.memberships.models import Membership
from app.modules.rag.schemas import (
    RAGChunkResponse,
    RAGConfidenceResponse,
    RAGQueryRequest,
    RAGQueryResponse,
)
from app.modules.rag.service import RAGService

router = APIRouter(
    prefix="/rag",
    tags=["rag"],
)


@router.post(
    "/query",
    response_model=RAGQueryResponse,
    status_code=status.HTTP_200_OK,
)
async def query_rag(
    tenant_id: UUID,
    data: RAGQueryRequest,
    membership: Membership = Depends(require_tenant_member),
    session: AsyncSession = Depends(get_db_session),
) -> RAGQueryResponse:

    # The session dependency is intentionally present
    # because the API layer is part of the application
    # boundary and may later need database-backed
    # knowledge-base authorization.

    del session
    del membership

    service = RAGService()

    try:
        result = await service.answer(
            question=data.question,
            tenant_id=tenant_id,
            knowledge_base_id=data.knowledge_base_id,
            retrieval_k=data.retrieval_k,
            final_k=data.final_k,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return RAGQueryResponse(
        question=result.question,
        answer=result.answer,
        confidence=RAGConfidenceResponse(
            level=result.confidence.level,
            score=result.confidence.score,
            best_score=result.confidence.best_score,
            score_gap=result.confidence.score_gap,
            chunk_count=result.confidence.chunk_count,
        ),
        chunks=[
            RAGChunkResponse(
                document_id=chunk.document_id,
                chunk_index=chunk.chunk_index,
                text=chunk.text,
                retrieval_score=chunk.retrieval_score,
                reranker_score=chunk.reranker_score,
            )
            for chunk in result.chunks
        ],
    )
