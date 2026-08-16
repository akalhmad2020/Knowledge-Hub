from uuid import UUID

import pytest

from app.infrastructure.reranker.service import RerankerService
from app.modules.retrieval.context import ContextBuilder
from app.modules.retrieval.relevance import RelevancePolicy
from app.modules.retrieval.service import RetrieverService


TENANT_ID = UUID(
    "a750a086-4e2f-4176-8485-c56281c9a6e0"
)

KNOWLEDGE_BASE_ID = UUID(
    "91c0400a-06d5-4d40-b9b8-b825d0bfbb7b"
)

QUERY = "Who is Olly Richards?"


@pytest.mark.asyncio
async def test_complete_retrieval_pipeline() -> None:
    # =========================================================
    # 1. Retrieval
    # =========================================================

    retriever = RetrieverService()

    retrieved_chunks = await retriever.retrieve(
        query=QUERY,
        tenant_id=TENANT_ID,
        knowledge_base_id=KNOWLEDGE_BASE_ID,
        retrieval_k=20,
    )

    assert retrieved_chunks

    # =========================================================
    # 2. Reranking
    # =========================================================

    reranker = RerankerService()

    reranked_chunks = reranker.rerank(
        query=QUERY,
        chunks=retrieved_chunks,
    )

    assert reranked_chunks
    assert len(reranked_chunks) == len(
        retrieved_chunks
    )

    assert all(
        chunk.reranker_score is not None
        for chunk in reranked_chunks
    )

    # Verify descending reranker order.

    reranker_scores = [
        chunk.reranker_score
        for chunk in reranked_chunks
    ]

    assert reranker_scores == sorted(
        reranker_scores,
        reverse=True,
    )

    # =========================================================
    # 3. Relevance filtering
    # =========================================================

    relevance_policy = RelevancePolicy(
        max_chunks=5,
    )

    relevance = relevance_policy.filter(
        reranked_chunks
    )

    assert relevance.accepted
    assert len(relevance.accepted) <= 5

    # All accepted chunks must have a reranker score.

    assert all(
        chunk.reranker_score is not None
        for chunk in relevance.accepted
    )

    # =========================================================
    # 4. Context building
    # =========================================================

    context_builder = ContextBuilder(
        max_chunks=5,
        max_characters=12000,
    )

    context_result = context_builder.build(
        relevance.accepted
    )

    # =========================================================
    # 5. Final assertions
    # =========================================================

    assert context_result.context
    assert context_result.chunks

    assert len(
        context_result.chunks
    ) <= 5

    assert len(
        context_result.context
    ) <= 12000

    # Every selected chunk must appear in the context.

    for chunk in context_result.chunks:
        assert chunk.text.strip()
        assert chunk.text.strip() in (
            context_result.context
        )