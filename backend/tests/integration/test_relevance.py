from uuid import uuid4

from app.modules.retrieval.relevance import RelevancePolicy
from app.modules.retrieval.service import RetrievedChunk


def make_chunk(
    score: float,
    chunk_index: int,
) -> RetrievedChunk:
    return RetrievedChunk(
        retrieval_score=0.8,
        text=f"Test chunk {chunk_index}",
        document_id=uuid4(),
        chunk_index=chunk_index,
        reranker_score=score,
    )


def test_relevance_accepts_high_score_chunks() -> None:
    policy = RelevancePolicy(
        max_chunks=5,
    )

    chunks = [
        make_chunk(8.0, 0),
        make_chunk(7.5, 1),
        make_chunk(7.0, 2),
        make_chunk(2.0, 3),
    ]

    decision = policy.filter(chunks)

    assert decision.accepted
    assert decision.rejected

    assert all(
        chunk.reranker_score is not None
        for chunk in decision.accepted
    )


def test_relevance_respects_max_chunks() -> None:
    policy = RelevancePolicy(
        max_chunks=2,
    )

    chunks = [
        make_chunk(8.0, 0),
        make_chunk(7.9, 1),
        make_chunk(7.8, 2),
        make_chunk(7.7, 3),
    ]

    decision = policy.filter(chunks)

    assert len(decision.accepted) <= 2


def test_relevance_rejects_unscored_chunks() -> None:
    policy = RelevancePolicy()

    scored = make_chunk(8.0, 0)

    unscored = RetrievedChunk(
        retrieval_score=0.8,
        text="Unscored chunk",
        document_id=uuid4(),
        chunk_index=1,
        reranker_score=None,
    )

    decision = policy.filter(
        [scored, unscored]
    )

    assert unscored in decision.rejected
    assert unscored not in decision.accepted


def test_relevance_empty_input() -> None:
    policy = RelevancePolicy()

    decision = policy.filter([])

    assert decision.accepted == []
    assert decision.rejected == []
    assert decision.best_score == 0.0
    assert decision.score_gap == 0.0
    assert decision.confidence == 0.0


def test_relevance_results_are_sorted() -> None:
    policy = RelevancePolicy(
        max_chunks=5,
    )

    chunks = [
        make_chunk(5.0, 0),
        make_chunk(9.0, 1),
        make_chunk(7.0, 2),
    ]

    decision = policy.filter(chunks)

    scores = [
        chunk.reranker_score
        for chunk in decision.accepted
    ]

    assert scores == sorted(
        scores,
        reverse=True,
    )