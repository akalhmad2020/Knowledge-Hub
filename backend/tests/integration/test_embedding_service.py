import math

import pytest

from app.infrastructure.embeddings.service import EmbeddingService


def test_create_embedding() -> None:
    service = EmbeddingService()

    text = (
        "Artificial Intelligence is transforming many industries. "
        "Machine learning allows computers to learn patterns from data."
    )

    embedding = service.create_embedding(text)

    assert isinstance(embedding, list)
    assert len(embedding) == 384

    assert all(
        math.isfinite(value)
        for value in embedding
    )

    norm = math.sqrt(
        sum(value * value for value in embedding)
    )

    assert math.isclose(
        norm,
        1.0,
        rel_tol=1e-5,
        abs_tol=1e-5,
    )


def test_create_embeddings() -> None:
    service = EmbeddingService()

    texts = [
        "Artificial Intelligence is transforming many industries.",
        "Machine learning allows computers to learn patterns from data.",
        "Retrieval Augmented Generation combines retrieval with LLMs.",
    ]

    embeddings = service.create_embeddings(texts)

    assert len(embeddings) == len(texts)

    for embedding in embeddings:
        assert isinstance(embedding, list)
        assert len(embedding) == 384

        assert all(
            math.isfinite(value)
            for value in embedding
        )

        norm = math.sqrt(
            sum(value * value for value in embedding)
        )

        assert math.isclose(
            norm,
            1.0,
            rel_tol=1e-5,
            abs_tol=1e-5,
        )


def test_create_embedding_rejects_empty_text() -> None:
    service = EmbeddingService()

    with pytest.raises(ValueError, match="Text cannot be empty"):
        service.create_embedding("")


def test_create_embedding_rejects_whitespace_text() -> None:
    service = EmbeddingService()

    with pytest.raises(ValueError, match="Text cannot be empty"):
        service.create_embedding("   ")


def test_create_embeddings_returns_empty_for_empty_input() -> None:
    service = EmbeddingService()

    assert service.create_embeddings([]) == []


def test_create_embeddings_rejects_empty_text() -> None:
    service = EmbeddingService()

    with pytest.raises(
        ValueError,
        match="Texts cannot contain empty values",
    ):
        service.create_embeddings(
            [
                "valid text",
                "",
            ]
        )


def test_create_embeddings_rejects_whitespace_text() -> None:
    service = EmbeddingService()

    with pytest.raises(
        ValueError,
        match="Texts cannot contain empty values",
    ):
        service.create_embeddings(
            [
                "valid text",
                "   ",
            ]
        )