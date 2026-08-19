from functools import lru_cache

from sentence_transformers import CrossEncoder

from app.modules.retrieval.service import RetrievedChunk


class RerankerService:
    """
    Shared Cross-Encoder reranking service.

    The CrossEncoder model is loaded once and reused
    for all reranking requests within the API process.
    """

    DEFAULT_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"

    def __init__(
        self,
        *,
        model_name: str = DEFAULT_MODEL,
    ) -> None:
        self.model = CrossEncoder(
            model_name,
            device="cpu",
        )

    def rerank(
        self,
        *,
        query: str,
        chunks: list[RetrievedChunk],
    ) -> list[RetrievedChunk]:
        """
        Assign Cross-Encoder scores and sort chunks
        from highest relevance to lowest relevance.
        """

        query = query.strip()

        if not query:
            raise ValueError("Query cannot be empty")

        if not chunks:
            return []

        pairs = [
            (query, chunk.text)
            for chunk in chunks
        ]

        scores = self.model.predict(
            pairs,
            show_progress_bar=False,
        )

        reranked_chunks: list[RetrievedChunk] = []

        for chunk, score in zip(
            chunks,
            scores,
            strict=True,
        ):
            reranked_chunks.append(
                RetrievedChunk(
                    retrieval_score=chunk.retrieval_score,
                    text=chunk.text,
                    document_id=chunk.document_id,
                    chunk_index=chunk.chunk_index,
                    reranker_score=float(score),
                )
            )

        reranked_chunks.sort(
            key=lambda chunk: (
                chunk.reranker_score
                if chunk.reranker_score is not None
                else float("-inf")
            ),
            reverse=True,
        )

        return reranked_chunks


@lru_cache(maxsize=1)
def get_reranker_service() -> RerankerService:
    """
    Return the shared RerankerService instance.

    The CrossEncoder model is loaded only once per API process.
    """
    return RerankerService()