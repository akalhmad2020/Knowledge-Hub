from uuid import UUID

import pytest

from app.modules.rag.service import (
    RAGResult,
    RAGService,
)

TENANT_ID = UUID(
    "a750a086-4e2f-4176-8485-c56281c9a6e0"
)

KNOWLEDGE_BASE_ID = UUID(
    "91c0400a-06d5-4d40-b9b8-b825d0bfbb7b"
)

QUESTION = (
    "What qualifications does Olly Richards have?"
)


@pytest.mark.asyncio
async def test_rag_pipeline() -> None:
    """
    Integration test for the complete RAG pipeline.
    """

    rag = RAGService()

    result = await rag.answer(
        question=QUESTION,
        tenant_id=TENANT_ID,
        knowledge_base_id=KNOWLEDGE_BASE_ID,
        retrieval_k=20,
        final_k=5,
    )

    # =========================================================
    # Result
    # =========================================================

    assert isinstance(
        result,
        RAGResult,
    )

    # =========================================================
    # Question
    # =========================================================

    assert result.question == QUESTION

    # =========================================================
    # Answer
    # =========================================================

    assert isinstance(
        result.answer,
        str,
    )

    assert result.answer.strip()

    # =========================================================
    # Confidence
    # =========================================================

    assert result.confidence is not None

    assert isinstance(
        result.confidence.score,
        float,
    )

    assert 0.0 <= result.confidence.score <= 1.0

    assert isinstance(
        result.confidence.can_answer,
        bool,
    )

    # =========================================================
    # Chunks
    # =========================================================

    assert isinstance(
        result.chunks,
        list,
    )

    if result.confidence.can_answer:
        assert result.chunks

        assert len(result.chunks) <= 5

        for chunk in result.chunks:
            assert chunk.text.strip()

            assert isinstance(
                chunk.document_id,
                UUID,
            )

            assert isinstance(
                chunk.chunk_index,
                int,
            )

            assert isinstance(
                chunk.retrieval_score,
                float,
            )

            assert chunk.reranker_score is not None

    # =========================================================
    # Debug output
    # =========================================================

    print("\n" + "=" * 80)
    print("RAG PIPELINE TEST")
    print("=" * 80)

    print("\nQUESTION")
    print("-" * 80)
    print(result.question)

    print("\nANSWER")
    print("-" * 80)
    print(result.answer)

    print("\nCONFIDENCE")
    print("-" * 80)

    print(
        f"Level: {result.confidence.level}"
    )

    print(
        f"Confidence Score: "
        f"{result.confidence.score:.2f}"
    )

    print(
        f"Best Reranker Score: "
        f"{result.confidence.best_score:.4f}"
    )

    print(
        f"Score Gap: "
        f"{result.confidence.score_gap:.4f}"
    )

    print(
        f"Relevant Chunks: "
        f"{result.confidence.chunk_count}"
    )

    print(
        f"Can Answer: "
        f"{result.confidence.can_answer}"
    )

    print("\nSOURCES")
    print("-" * 80)

    if not result.chunks:
        print("No relevant sources found.")
    else:
        for index, chunk in enumerate(
            result.chunks,
            start=1,
        ):
            reranker_score = (
                "N/A"
                if chunk.reranker_score is None
                else f"{chunk.reranker_score:.4f}"
            )

            print(
                f"{index}. "
                f"Document: {chunk.document_id}"
                f" | Chunk: {chunk.chunk_index}"
                f" | Retrieval: "
                f"{chunk.retrieval_score:.4f}"
                f" | Reranker: "
                f"{reranker_score}"
            )

    print("\n" + "=" * 80)