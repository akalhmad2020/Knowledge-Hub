import asyncio
from uuid import UUID

import pytest

from app.modules.rag.service import RAGResult, RAGService


TENANT_ID = UUID(
    "a750a086-4e2f-4176-8485-c56281c9a6e0"
)

KNOWLEDGE_BASE_ID = UUID(
    "91c0400a-06d5-4d40-b9b8-b825d0bfbb7b"
)

QUESTION = "What qualifications does Olly Richards have?"


@pytest.mark.asyncio
async def test_rag_pipeline() -> None:
    """
    Integration test for the complete RAG pipeline.

    Pipeline:

        Question
            ↓
        Embedding
            ↓
        Qdrant Retrieval
            ↓
        Candidate Chunks
            ↓
        Cross-Encoder Reranking
            ↓
        Relevance Filtering
            ↓
        Confidence Evaluation
            ↓
        Context Management
            ↓
        Prompt Builder
            ↓
        Ollama
            ↓
        Final Answer
    """

    # ==================================================
    # 1. Create RAG service
    # ==================================================

    rag = RAGService()

    # ==================================================
    # 2. Execute complete RAG pipeline
    # ==================================================

    result = await rag.answer(
        question=QUESTION,
        tenant_id=TENANT_ID,
        knowledge_base_id=KNOWLEDGE_BASE_ID,
        retrieval_k=20,
        final_k=5,
    )

    # ==================================================
    # 3. Validate result type
    # ==================================================

    assert isinstance(
        result,
        RAGResult,
    )

    # ==================================================
    # 4. Validate question
    # ==================================================

    assert result.question == QUESTION

    # ==================================================
    # 5. Validate answer
    # ==================================================

    assert isinstance(
        result.answer,
        str,
    )

    assert result.answer.strip()

    # ==================================================
    # 6. Validate confidence
    # ==================================================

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

    # ==================================================
    # 7. Validate chunks
    # ==================================================

    assert isinstance(
        result.chunks,
        list,
    )

    # If the system decided that it can answer,
    # relevant chunks must exist.

    if result.confidence.can_answer:

        assert result.chunks

        assert (
            len(result.chunks)
            <= 5
        )

        for chunk in result.chunks:

            assert chunk.text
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

    # ==================================================
    # 8. Display result
    # ==================================================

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
        f"Level: "
        f"{result.confidence.level}"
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

        print(
            "No relevant sources found."
        )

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


# ======================================================
# Optional direct execution
# ======================================================


async def main() -> None:
    """
    Allows running the integration test manually:

        python tests/integration/test_rag.py
    """

    await test_rag_pipeline()


if __name__ == "__main__":
    asyncio.run(main())