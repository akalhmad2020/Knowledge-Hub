from uuid import uuid4

from app.modules.rag.context import ContextManager
from app.modules.retrieval.service import RetrievedChunk


def make_chunk(
    text: str,
    chunk_index: int,
    reranker_score: float,
) -> RetrievedChunk:
    return RetrievedChunk(
        retrieval_score=0.8,
        text=text,
        document_id=uuid4(),
        chunk_index=chunk_index,
        reranker_score=reranker_score,
    )


def test_context_manager_builds_context() -> None:
    manager = ContextManager(
        max_chunks=5,
        max_characters=12000,
    )

    chunks = [
        make_chunk(
            "Artificial Intelligence is transforming industries.",
            0,
            8.5,
        ),
        make_chunk(
            "Machine learning allows computers to learn patterns.",
            1,
            7.8,
        ),
    ]

    result = manager.build(chunks)

    assert result.context
    assert len(result.chunks) == 2

    assert "Artificial Intelligence" in result.context
    assert "Machine learning" in result.context

    assert result.token_estimate > 0


def test_context_manager_preserves_chunk_order() -> None:
    manager = ContextManager()

    chunks = [
        make_chunk("First chunk", 0, 9.0),
        make_chunk("Second chunk", 1, 8.0),
        make_chunk("Third chunk", 2, 7.0),
    ]

    result = manager.build(chunks)

    assert [
        chunk.chunk_index
        for chunk in result.chunks
    ] == [0, 1, 2]


def test_context_manager_respects_max_chunks() -> None:
    manager = ContextManager(
        max_chunks=2,
    )

    chunks = [
        make_chunk("Chunk 1", 0, 9.0),
        make_chunk("Chunk 2", 1, 8.0),
        make_chunk("Chunk 3", 2, 7.0),
        make_chunk("Chunk 4", 3, 6.0),
    ]

    result = manager.build(chunks)

    assert len(result.chunks) == 2


def test_context_manager_respects_character_limit() -> None:
    manager = ContextManager(
        max_chunks=5,
        max_characters=100,
    )

    chunks = [
        make_chunk(
            "A" * 80,
            0,
            9.0,
        ),
        make_chunk(
            "B" * 80,
            1,
            8.0,
        ),
    ]

    result = manager.build(chunks)

    # The formatted context contains metadata in addition
    # to the chunk text, so the first chunk itself may exceed
    # the character budget.
    assert len(result.context) <= 100
    assert len(result.chunks) <= 1


def test_context_manager_empty_input() -> None:
    manager = ContextManager()

    result = manager.build([])

    assert result.context == ""
    assert result.chunks == []
    assert result.token_estimate == 0


def test_context_manager_ignores_empty_text() -> None:
    manager = ContextManager()

    chunks = [
        make_chunk("", 0, 9.0),
        make_chunk("Valid chunk", 1, 8.0),
    ]

    result = manager.build(chunks)

    assert len(result.chunks) == 1
    assert result.chunks[0].chunk_index == 1
    assert "Valid chunk" in result.context


def test_context_manager_deduplicates_chunks() -> None:
    manager = ContextManager()

    document_id = uuid4()

    first = RetrievedChunk(
        retrieval_score=0.8,
        text="First occurrence",
        document_id=document_id,
        chunk_index=0,
        reranker_score=9.0,
    )

    duplicate = RetrievedChunk(
        retrieval_score=0.7,
        text="Duplicate occurrence",
        document_id=document_id,
        chunk_index=0,
        reranker_score=8.0,
    )

    result = manager.build(
        [
            first,
            duplicate,
        ]
    )

    assert len(result.chunks) == 1
    assert result.chunks[0] is first
    assert "First occurrence" in result.context
    assert "Duplicate occurrence" not in result.context