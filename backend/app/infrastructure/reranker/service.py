from sentence_transformers import CrossEncoder

from app.modules.retrieval.service import RetrievedChunk


class RerankerService:
    """
    Reranks retrieved chunks using a Cross-Encoder.

    Responsibility:

        Query + Candidate Chunks
                    ↓
             Cross-Encoder
                    ↓
          Ranked RetrievedChunks

    This service does NOT perform relevance filtering.
    """

    def __init__(
        self,
        *,
        model_name: str = (
            "cross-encoder/ms-marco-MiniLM-L-6-v2"
        ),
    ):
        self.model = CrossEncoder(
            model_name
        )

    def rerank(
        self,
        *,
        query: str,
        chunks: list[RetrievedChunk],
    ) -> list[RetrievedChunk]:

        query = query.strip()

        if not query:
            raise ValueError(
                "Query cannot be empty"
            )

        if not chunks:
            return []

        # ---------------------------------------------
        # Build query/document pairs
        # ---------------------------------------------

        pairs = [
            (query, chunk.text)
            for chunk in chunks
        ]

        # ---------------------------------------------
        # Cross-Encoder scoring
        # ---------------------------------------------

        scores = self.model.predict(
            pairs,
            show_progress_bar=False,
        )

        # ---------------------------------------------
        # Attach reranker scores
        # ---------------------------------------------

        reranked_chunks: list[RetrievedChunk] = []

        for chunk, score in zip(
            chunks,
            scores,
        ):
            reranked_chunks.append(
                RetrievedChunk(
                    retrieval_score=(
                        chunk.retrieval_score
                    ),
                    text=chunk.text,
                    document_id=chunk.document_id,
                    chunk_index=chunk.chunk_index,
                    reranker_score=float(score),
                )
            )

        # ---------------------------------------------
        # Sort by reranker score
        # ---------------------------------------------

        reranked_chunks.sort(
            key=lambda chunk: (
                chunk.reranker_score
                if chunk.reranker_score is not None
                else float("-inf")
            ),
            reverse=True,
        )

        return reranked_chunks