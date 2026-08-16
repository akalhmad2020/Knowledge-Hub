from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class RetrievalMetricResult:
    recall_at_k: float
    hit: bool
    reciprocal_rank: float


def _is_relevant(
    *,
    document_id: UUID,
    chunk_index: int,
    expected_document_id: UUID | None,
    expected_chunk_indices: frozenset[int],
) -> bool:

    if expected_document_id is None:
        return False

    return (
        document_id == expected_document_id
        and chunk_index in expected_chunk_indices
    )


def calculate_recall_at_k(
    *,
    retrieved_chunks,
    expected_document_id: UUID | None,
    expected_chunk_indices: frozenset[int],
) -> float:

    if (
        expected_document_id is None
        or not expected_chunk_indices
    ):
        return 0.0

    relevant_found = sum(
        1
        for chunk in retrieved_chunks
        if _is_relevant(
            document_id=chunk.document_id,
            chunk_index=chunk.chunk_index,
            expected_document_id=expected_document_id,
            expected_chunk_indices=expected_chunk_indices,
        )
    )

    return (
        relevant_found
        / len(expected_chunk_indices)
    )


def calculate_hit_rate(
    *,
    retrieved_chunks,
    expected_document_id: UUID | None,
    expected_chunk_indices: frozenset[int],
) -> float:

    if expected_document_id is None:
        return 0.0

    for chunk in retrieved_chunks:

        if _is_relevant(
            document_id=chunk.document_id,
            chunk_index=chunk.chunk_index,
            expected_document_id=expected_document_id,
            expected_chunk_indices=expected_chunk_indices,
        ):
            return 1.0

    return 0.0


def calculate_mrr(
    *,
    retrieved_chunks,
    expected_document_id: UUID | None,
    expected_chunk_indices: frozenset[int],
) -> float:

    if expected_document_id is None:
        return 0.0

    for rank, chunk in enumerate(
        retrieved_chunks,
        start=1,
    ):

        if _is_relevant(
            document_id=chunk.document_id,
            chunk_index=chunk.chunk_index,
            expected_document_id=expected_document_id,
            expected_chunk_indices=expected_chunk_indices,
        ):
            return 1.0 / rank

    return 0.0


def calculate_retrieval_metrics(
    *,
    retrieved_chunks,
    expected_document_id: UUID | None,
    expected_chunk_indices: frozenset[int],
) -> RetrievalMetricResult:

    recall = calculate_recall_at_k(
        retrieved_chunks=retrieved_chunks,
        expected_document_id=expected_document_id,
        expected_chunk_indices=expected_chunk_indices,
    )

    hit = calculate_hit_rate(
        retrieved_chunks=retrieved_chunks,
        expected_document_id=expected_document_id,
        expected_chunk_indices=expected_chunk_indices,
    )

    mrr = calculate_mrr(
        retrieved_chunks=retrieved_chunks,
        expected_document_id=expected_document_id,
        expected_chunk_indices=expected_chunk_indices,
    )

    return RetrievalMetricResult(
        recall_at_k=recall,
        hit=bool(hit),
        reciprocal_rank=mrr,
    )