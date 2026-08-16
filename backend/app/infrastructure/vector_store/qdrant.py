import os
from uuid import UUID

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PointStruct,
    ScoredPoint,
    VectorParams,
)


class QdrantService:
    """
    Service responsible for interacting with Qdrant.

    Qdrant stores vector representations of document chunks.

    PostgreSQL remains the canonical source for:
        - document chunks
        - chunk text
        - document metadata

    Qdrant stores:
        - embedding vector
        - retrieval payload
        - identifiers required to locate the chunk
    """

    COLLECTION_NAME = "knowledgehub_chunks"

    # all-MiniLM-L6-v2
    VECTOR_SIZE = 384

    DEFAULT_HOST = "localhost"
    DEFAULT_PORT = 6333

    def __init__(
        self,
        host: str | None = None,
        port: int | None = None,
    ) -> None:
        resolved_host = (
            host
            or os.getenv(
                "QDRANT_HOST",
                self.DEFAULT_HOST,
            )
        )

        resolved_port = (
            port
            if port is not None
            else int(
                os.getenv(
                    "QDRANT_PORT",
                    str(self.DEFAULT_PORT),
                )
            )
        )

        self.client = QdrantClient(
            host=resolved_host,
            port=resolved_port,
        )

    # =========================================================
    # COLLECTION
    # =========================================================

    def ensure_collection(self) -> None:
        """
        Create the collection if it does not already exist.
        """

        collections = self.client.get_collections()

        exists = any(
            collection.name == self.COLLECTION_NAME
            for collection in collections.collections
        )

        if exists:
            return

        self.client.create_collection(
            collection_name=self.COLLECTION_NAME,
            vectors_config=VectorParams(
                size=self.VECTOR_SIZE,
                distance=Distance.COSINE,
            ),
        )

    # =========================================================
    # VALIDATION
    # =========================================================

    def _validate_embedding(
        self,
        embedding: list[float],
    ) -> None:
        if len(embedding) != self.VECTOR_SIZE:
            raise ValueError(
                f"Expected embedding dimension "
                f"{self.VECTOR_SIZE}, "
                f"got {len(embedding)}"
            )

    # =========================================================
    # UPSERT ONE
    # =========================================================

    def upsert_embedding(
        self,
        point_id: UUID,
        embedding: list[float],
        *,
        tenant_id: UUID,
        knowledge_base_id: UUID,
        document_id: UUID,
        chunk_index: int,
        text: str,
    ) -> None:
        """
        Store one document chunk embedding.

        IMPORTANT:
            point_id must be the same UUID as DocumentChunk.id.
        """

        self._validate_embedding(embedding)

        if chunk_index < 0:
            raise ValueError(
                "chunk_index cannot be negative"
            )

        if not text or not text.strip():
            raise ValueError(
                "Chunk text cannot be empty"
            )

        self.ensure_collection()

        point = PointStruct(
            id=str(point_id),
            vector=embedding,
            payload={
                "tenant_id": str(tenant_id),
                "knowledge_base_id": str(
                    knowledge_base_id
                ),
                "document_id": str(document_id),
                "chunk_id": str(point_id),
                "chunk_index": chunk_index,
                "text": text,
            },
        )

        self.client.upsert(
            collection_name=self.COLLECTION_NAME,
            points=[point],
        )

    # =========================================================
    # UPSERT MANY
    # =========================================================

    def upsert_embeddings(
        self,
        points: list[PointStruct],
    ) -> None:
        """
        Store multiple embeddings in one Qdrant operation.
        """

        if not points:
            return

        self.ensure_collection()

        for point in points:
            vector = point.vector

            if not isinstance(vector, list):
                raise ValueError(
                    "Point vector must be a list"
                )

            self._validate_embedding(vector)

        self.client.upsert(
            collection_name=self.COLLECTION_NAME,
            points=points,
        )

    # =========================================================
    # BUILD POINTS
    # =========================================================

    def build_embedding_points(
        self,
        *,
        embeddings: list[list[float]],
        chunk_ids: list[UUID],
        tenant_id: UUID,
        knowledge_base_id: UUID,
        document_id: UUID,
        chunk_indexes: list[int],
        texts: list[str],
    ) -> list[PointStruct]:
        """
        Build Qdrant PointStruct objects without sending them.

        The lists must correspond one-to-one.
        """

        lengths = {
            len(embeddings),
            len(chunk_ids),
            len(chunk_indexes),
            len(texts),
        }

        if len(lengths) != 1:
            raise ValueError(
                "Embeddings and chunk metadata "
                "must have the same length"
            )

        points: list[PointStruct] = []

        for embedding, chunk_id, chunk_index, text in zip(
            embeddings,
            chunk_ids,
            chunk_indexes,
            texts,
            strict=True,
        ):
            self._validate_embedding(embedding)

            if chunk_index < 0:
                raise ValueError(
                    "chunk_index cannot be negative"
                )

            if not text or not text.strip():
                raise ValueError(
                    "Chunk text cannot be empty"
                )

            points.append(
                PointStruct(
                    id=str(chunk_id),
                    vector=embedding,
                    payload={
                        "tenant_id": str(tenant_id),
                        "knowledge_base_id": str(
                            knowledge_base_id
                        ),
                        "document_id": str(document_id),
                        "chunk_id": str(chunk_id),
                        "chunk_index": chunk_index,
                        "text": text,
                    },
                )
            )

        return points

    # =========================================================
    # SEARCH
    # =========================================================

    def search(
        self,
        query_vector: list[float],
        *,
        tenant_id: UUID,
        knowledge_base_id: UUID,
        limit: int = 5,
    ) -> list[ScoredPoint]:
        """
        Search similar document chunks.

        Results are isolated by tenant and knowledge base.
        """

        self._validate_embedding(query_vector)

        if limit <= 0:
            raise ValueError(
                "Limit must be greater than zero"
            )

        self.ensure_collection()

        query_filter = Filter(
            must=[
                FieldCondition(
                    key="tenant_id",
                    match=MatchValue(
                        value=str(tenant_id)
                    ),
                ),
                FieldCondition(
                    key="knowledge_base_id",
                    match=MatchValue(
                        value=str(
                            knowledge_base_id
                        )
                    ),
                ),
            ]
        )

        results = self.client.query_points(
            collection_name=self.COLLECTION_NAME,
            query=query_vector,
            query_filter=query_filter,
            limit=limit,
            with_payload=True,
        )

        return results.points

    # =========================================================
    # DELETE DOCUMENT
    # =========================================================

    def delete_by_document(
        self,
        *,
        document_id: UUID,
        tenant_id: UUID,
        knowledge_base_id: UUID,
    ) -> None:
        """
        Delete all vectors belonging to one document.
        """

        self.ensure_collection()

        document_filter = Filter(
            must=[
                FieldCondition(
                    key="tenant_id",
                    match=MatchValue(
                        value=str(tenant_id)
                    ),
                ),
                FieldCondition(
                    key="knowledge_base_id",
                    match=MatchValue(
                        value=str(
                            knowledge_base_id
                        )
                    ),
                ),
                FieldCondition(
                    key="document_id",
                    match=MatchValue(
                        value=str(document_id)
                    ),
                ),
            ]
        )

        self.client.delete(
            collection_name=self.COLLECTION_NAME,
            points_selector=document_filter,
        )

    # =========================================================
    # COUNT ALL
    # =========================================================

    def count(self) -> int:
        """
        Return total number of vectors in the collection.
        """

        self.ensure_collection()

        result = self.client.count(
            collection_name=self.COLLECTION_NAME,
            exact=True,
        )

        return result.count

    # =========================================================
    # COUNT DOCUMENT
    # =========================================================

    def count_by_document(
        self,
        *,
        document_id: UUID,
        tenant_id: UUID,
        knowledge_base_id: UUID,
    ) -> int:
        """
        Count vectors belonging to a specific document.
        """

        self.ensure_collection()

        document_filter = Filter(
            must=[
                FieldCondition(
                    key="tenant_id",
                    match=MatchValue(
                        value=str(tenant_id)
                    ),
                ),
                FieldCondition(
                    key="knowledge_base_id",
                    match=MatchValue(
                        value=str(
                            knowledge_base_id
                        )
                    ),
                ),
                FieldCondition(
                    key="document_id",
                    match=MatchValue(
                        value=str(document_id)
                    ),
                ),
            ]
        )

        result = self.client.count(
            collection_name=self.COLLECTION_NAME,
            count_filter=document_filter,
            exact=True,
        )

        return result.count