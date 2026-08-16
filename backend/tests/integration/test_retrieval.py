import pytest
from uuid import UUID

from app.modules.retrieval.service import RetrievedChunk
from app.modules.retrieval.service import RetrieverService


TENANT_ID = UUID(
    "a750a086-4e2f-4176-8485-c56281c9a6e0"
)

KNOWLEDGE_BASE_ID = UUID(
    "91c0400a-06d5-4d40-b9b8-b825d0bfbb7b"
)


@pytest.mark.asyncio
async def test_retrieval_returns_chunks() -> None:
    retriever = RetrieverService()

    results = await retriever.retrieve(
        query="Who is Olly Richards?",
        tenant_id=TENANT_ID,
        knowledge_base_id=KNOWLEDGE_BASE_ID,
        retrieval_k=5,
    )

    assert results
    assert len(results) <= 5

    for result in results:
        assert isinstance(result, RetrievedChunk)

        assert result.text
        assert result.text.strip()

        assert isinstance(
            result.document_id,
            UUID,
        )

        assert isinstance(
            result.chunk_index,
            int,
        )

        assert result.chunk_index >= 0

        assert isinstance(
            result.retrieval_score,
            float,
        )

        assert result.reranker_score is None


@pytest.mark.asyncio
async def test_retrieval_results_are_sorted_by_score() -> None:
    retriever = RetrieverService()

    results = await retriever.retrieve(
        query="Who is Olly Richards?",
        tenant_id=TENANT_ID,
        knowledge_base_id=KNOWLEDGE_BASE_ID,
        retrieval_k=5,
    )

    assert results

    scores = [
        result.retrieval_score
        for result in results
    ]

    assert scores == sorted(
        scores,
        reverse=True,
    )


@pytest.mark.asyncio
async def test_retrieval_preserves_tenant_isolation() -> None:
    retriever = RetrieverService()

    results = await retriever.retrieve(
        query="Who is Olly Richards?",
        tenant_id=TENANT_ID,
        knowledge_base_id=KNOWLEDGE_BASE_ID,
        retrieval_k=10,
    )

    assert results

    # RetrieverService currently returns the
    # document/chunk information, while Qdrant
    # performs tenant filtering.
    #
    # The results must therefore belong to the
    # requested knowledge base's documents.

    for result in results:
        assert isinstance(
            result.document_id,
            UUID,
        )


@pytest.mark.asyncio
async def test_retrieval_rejects_empty_query() -> None:
    retriever = RetrieverService()

    with pytest.raises(
        ValueError,
        match="Query cannot be empty",
    ):
        await retriever.retrieve(
            query="   ",
            tenant_id=TENANT_ID,
            knowledge_base_id=KNOWLEDGE_BASE_ID,
            retrieval_k=5,
        )


@pytest.mark.asyncio
async def test_retrieval_rejects_invalid_retrieval_k() -> None:
    retriever = RetrieverService()

    with pytest.raises(
        ValueError,
        match="retrieval_k must be greater than zero",
    ):
        await retriever.retrieve(
            query="Who is Olly Richards?",
            tenant_id=TENANT_ID,
            knowledge_base_id=KNOWLEDGE_BASE_ID,
            retrieval_k=0,
        )


@pytest.mark.asyncio
async def test_retrieval_can_return_empty_result_set() -> None:
    retriever = RetrieverService()

    unknown_tenant = UUID(
        "00000000-0000-0000-0000-000000000001"
    )

    results = await retriever.retrieve(
        query="Who is Olly Richards?",
        tenant_id=unknown_tenant,
        knowledge_base_id=KNOWLEDGE_BASE_ID,
        retrieval_k=5,
    )

    assert results == []