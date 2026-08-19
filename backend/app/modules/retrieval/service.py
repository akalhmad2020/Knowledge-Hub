from dataclasses import dataclass
from uuid import UUID

from app.infrastructure.embeddings.service import (
    EmbeddingService,
    get_embedding_service,
)
from app.infrastructure.vector_store.qdrant import QdrantService


@dataclass
class RetrievedChunk:
    """
    A chunk retrieved from the vector database.

    retrieval_score:
        Similarity score returned by Qdrant.

    reranker_score:
        Relevance score returned by the Cross-Encoder.
        It is None until reranking happens.
    """

    retrieval_score: float
    text: str
    document_id: UUID
    chunk_index: int
    reranker_score: float | None = None


class RetrieverService:
    """
    Retrieves candidate chunks from Qdrant.

    Responsibility:

        Query
          ↓
        Embedding
          ↓
        Qdrant
          ↓
        Candidate RetrievedChunk objects

    This service does NOT perform reranking.
    """

    def __init__(
        self,
        *,
        embedding_service: EmbeddingService | None = None,
        vector_store: QdrantService | None = None,
    ) -> None:
        # =========================================================
        # Shared embedding model
        # =========================================================

        self.embedding_service = (
            embedding_service
            if embedding_service is not None
            else get_embedding_service()
        )

        # =========================================================
        # Vector store
        # =========================================================

        self.vector_store = (
            vector_store
            if vector_store is not None
            else QdrantService()
        )

    async def retrieve(
        self,
        *,
        query: str,
        tenant_id: UUID,
        knowledge_base_id: UUID,
        retrieval_k: int = 20,
    ) -> list[RetrievedChunk]:
        """
        Retrieve candidate chunks for a query.

        Tenant and knowledge-base isolation is enforced
        by the vector store layer.
        """

        # =========================================================
        # 1. Validate query
        # =========================================================

        query = query.strip()

        if not query:
            raise ValueError("Query cannot be empty")

        # =========================================================
        # 2. Validate retrieval_k
        # =========================================================

        if retrieval_k <= 0:
            raise ValueError(
                "retrieval_k must be greater than zero"
            )

        # =========================================================
        # 3. Create query embedding
        # =========================================================

        query_embedding = (
            self.embedding_service.create_embedding(
                query
            )
        )

        # =========================================================
        # 4. Search Qdrant
        # =========================================================

        results = self.vector_store.search(
            query_embedding,
            tenant_id=tenant_id,
            knowledge_base_id=knowledge_base_id,
            limit=retrieval_k,
        )

        if not results:
            return []

        # =========================================================
        # 5. Convert Qdrant results
        # =========================================================

        retrieved_chunks: list[RetrievedChunk] = []

        for result in results:
            payload = result.payload or {}

            text = payload.get("text")
            document_id = payload.get("document_id")
            chunk_index = payload.get("chunk_index")

            # -----------------------------------------------------
            # Validate text
            # -----------------------------------------------------

            if not isinstance(text, str):
                continue

            text = text.strip()

            if not text:
                continue

            # -----------------------------------------------------
            # Validate document ID
            # -----------------------------------------------------

            if document_id is None:
                continue

            try:
                parsed_document_id = UUID(
                    str(document_id)
                )
            except (ValueError, TypeError):
                continue

            # -----------------------------------------------------
            # Validate chunk index
            # -----------------------------------------------------

            if chunk_index is None:
                continue

            try:
                parsed_chunk_index = int(chunk_index)
            except (ValueError, TypeError):
                continue

            if parsed_chunk_index < 0:
                continue

            # -----------------------------------------------------
            # Validate retrieval score
            # -----------------------------------------------------

            if result.score is None:
                continue

            try:
                retrieval_score = float(
                    result.score
                )
            except (ValueError, TypeError):
                continue

            # -----------------------------------------------------
            # Build RetrievedChunk
            # -----------------------------------------------------

            retrieved_chunks.append(
                RetrievedChunk(
                    retrieval_score=retrieval_score,
                    text=text,
                    document_id=parsed_document_id,
                    chunk_index=parsed_chunk_index,
                    reranker_score=None,
                )
            )

        # =========================================================
        # 6. Explicit ordering
        # =========================================================

        retrieved_chunks.sort(
            key=lambda chunk: chunk.retrieval_score,
            reverse=True,
        )

        return retrieved_chunks
    