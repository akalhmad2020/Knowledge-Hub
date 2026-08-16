import asyncio
from uuid import UUID

import pytest

from app.infrastructure.reranker.service import RerankerService
from app.modules.retrieval.service import RetrieverService


TENANT_ID = UUID(
    "a750a086-4e2f-4176-8485-c56281c9a6e0"
)

KNOWLEDGE_BASE_ID = UUID(
    "91c0400a-06d5-4d40-b9b8-b825d0bfbb7b"
)

QUERY = "Who is Olly Richards?"


@pytest.mark.asyncio
async def test_reranker_integration() -> None:
    # =========================================================
    # 1. Retrieve candidate chunks
    # =========================================================

    retriever = RetrieverService()

    chunks = await retriever.retrieve(
        query=QUERY,
        tenant_id=TENANT_ID,
        knowledge_base_id=KNOWLEDGE_BASE_ID,
        retrieval_k=20,
    )

    assert chunks

    # =========================================================
    # 2. Initialize reranker
    # =========================================================

    reranker = RerankerService()

    # =========================================================
    # 3. Rerank candidates
    # =========================================================

    reranked = reranker.rerank(
        query=QUERY,
        chunks=chunks,
    )

    # =========================================================
    # 4. Validate number of results
    # =========================================================

    assert reranked
    assert len(reranked) == len(chunks)

    # =========================================================
    # 5. Validate reranker scores
    # =========================================================

    for chunk in reranked:
        assert chunk.reranker_score is not None
        assert isinstance(
            chunk.reranker_score,
            float,
        )

    # =========================================================
    # 6. Validate descending order
    # =========================================================

    scores = [
        chunk.reranker_score
        for chunk in reranked
    ]

    assert scores == sorted(
        scores,
        reverse=True,
    )

    # =========================================================
    # 7. Validate chunk data was preserved
    # =========================================================

    for chunk in reranked:
        assert chunk.text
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


def main() -> None:
    """
    Optional manual integration runner.

    This allows:

        python tests/integration/test_reranker.py

    in addition to pytest.
    """

    async def run() -> None:
        retriever = RetrieverService()

        chunks = await retriever.retrieve(
            query=QUERY,
            tenant_id=TENANT_ID,
            knowledge_base_id=KNOWLEDGE_BASE_ID,
            retrieval_k=20,
        )

        assert chunks

        reranker = RerankerService()

        reranked = reranker.rerank(
            query=QUERY,
            chunks=chunks,
        )

        assert reranked
        assert len(reranked) == len(chunks)

        print()
        print("=" * 80)
        print("RERANKER INTEGRATION TEST")
        print("=" * 80)

        print(
            f"Retrieved candidates: {len(chunks)}"
        )

        print(
            f"Reranked candidates: {len(reranked)}"
        )

        print()
        print("=" * 80)
        print("RERANKED RESULTS")
        print("=" * 80)

        for index, chunk in enumerate(
            reranked[:5],
            start=1,
        ):
            print()
            print(f"Result #{index}")

            print(
                f"Retrieval score: "
                f"{chunk.retrieval_score:.4f}"
            )

            print(
                f"Reranker score: "
                f"{chunk.reranker_score:.4f}"
            )

            print(
                f"Document: "
                f"{chunk.document_id}"
            )

            print(
                f"Chunk: "
                f"{chunk.chunk_index}"
            )

            print("Text:")
            print(chunk.text[:500])

        print()
        print("=" * 80)
        print("Reranker Integration Test: PASSED")
        print("=" * 80)

    asyncio.run(run())


if __name__ == "__main__":
    main()