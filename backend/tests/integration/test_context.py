from uuid import uuid4

from app.modules.retrieval.context import ContextBuilder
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


def test_context_builder_builds_context() -> None:
    builder = ContextBuilder(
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

    result = builder.build(chunks)

    assert result.context
    assert len(result.chunks) == 2

    assert "Artificial Intelligence" in result.context
    assert "Machine learning" in result.context


def test_context_builder_preserves_chunk_order() -> None:
    builder = ContextBuilder()

    chunks = [
        make_chunk("First chunk", 0, 9.0),
        make_chunk("Second chunk", 1, 8.0),
        make_chunk("Third chunk", 2, 7.0),
    ]

    result = builder.build(chunks)

    assert [
        chunk.chunk_index
        for chunk in result.chunks
    ] == [0, 1, 2]


def test_context_builder_respects_max_chunks() -> None:
    builder = ContextBuilder(
        max_chunks=2,
    )

    chunks = [
        make_chunk("Chunk 1", 0, 9.0),
        make_chunk("Chunk 2", 1, 8.0),
        make_chunk("Chunk 3", 2, 7.0),
        make_chunk("Chunk 4", 3, 6.0),
    ]

    result = builder.build(chunks)

    assert len(result.chunks) == 2


def test_context_builder_respects_character_limit() -> None:
    builder = ContextBuilder(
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

    result = builder.build(chunks)

    assert len(result.chunks) == 1
    assert len(result.context) <= 100


def test_context_builder_empty_input() -> None:
    builder = ContextBuilder()

    result = builder.build([])

    assert result.context == ""
    assert result.chunks == []


def test_context_builder_ignores_empty_text() -> None:
    builder = ContextBuilder()

    chunks = [
        make_chunk("", 0, 9.0),
        make_chunk("Valid chunk", 1, 8.0),
    ]

    result = builder.build(chunks)

    assert len(result.chunks) == 1
    assert result.chunks[0].chunk_index == 1
    assert "Valid chunk" in result.context