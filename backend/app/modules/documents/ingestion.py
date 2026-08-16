 
from pathlib import Path
from uuid import UUID

from qdrant_client.models import PointStruct
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.chunking.chunker import TextChunker
from app.infrastructure.embeddings.service import EmbeddingService
from app.infrastructure.pdf.extractor import PDFExtractor
from app.infrastructure.vector_store.qdrant import QdrantService
from app.modules.documents.chunk_models import DocumentChunk
from app.modules.documents.chunk_repository import DocumentChunkRepository


class DocumentIngestionService:
    """
    Handles document ingestion:

        PDF
        ↓
        Text extraction
        ↓
        Chunking
        ↓
        Embeddings
        ↓
        Remove previous chunks/vectors
        ↓
        PostgreSQL chunks
        ↓
        Qdrant vectors

    PostgreSQL remains the canonical source for document chunks.
    Qdrant stores the vector representations used for retrieval.

    Re-ingestion of an existing document replaces its previous
    chunks and vectors instead of creating duplicates.
    """

    def __init__(
        self,
        *,
        session: AsyncSession,
        extractor: PDFExtractor,
        chunker: TextChunker,
        embedding_service: EmbeddingService,
        qdrant_service: QdrantService,
    ):
        self.session = session
        self.extractor = extractor
        self.chunker = chunker
        self.embedding_service = embedding_service
        self.qdrant_service = qdrant_service

        self.chunk_repository = DocumentChunkRepository(
            session
        )

    async def ingest_document(
        self,
        *,
        document_id: UUID,
        tenant_id: UUID,
        knowledge_base_id: UUID,
        file_path: Path,
    ) -> int:
        """
        Ingest a document from PDF into PostgreSQL and Qdrant.

        Re-ingestion is supported:
        existing chunks and vectors belonging to the document
        are removed before the new ingestion is persisted.

        Returns:
            Number of newly created document chunks.
        """

        # =========================================================
        # 1. Extract text
        # =========================================================

        text = await self.extractor.extract_text(
            file_path
        )

        if not text.strip():
            raise ValueError(
                "Document contains no extractable text"
            )

        # =========================================================
        # 2. Chunk
        # =========================================================

        chunks = self.chunker.chunk_text(text)

        if not chunks:
            raise ValueError(
                "Document produced no chunks"
            )

        # =========================================================
        # 3. Generate embeddings
        # =========================================================

        embeddings = (
            self.embedding_service.create_embeddings(
                [chunk.text for chunk in chunks]
            )
        )

        if len(embeddings) != len(chunks):
            raise ValueError(
                "Number of embeddings does not match "
                "number of chunks"
            )

        # =========================================================
        # 4. Remove previous Qdrant vectors
        #
        # Re-ingestion replaces the existing vectors.
        # =========================================================

        self.qdrant_service.delete_by_document(
            document_id=document_id,
            tenant_id=tenant_id,
            knowledge_base_id=knowledge_base_id,
        )

        # =========================================================
        # 5. Remove previous PostgreSQL chunks
        #
        # This prevents conflicts with the unique index:
        #
        # (document_id, chunk_index)
        # =========================================================

        await self.chunk_repository.delete_by_document(
            document_id=document_id,
            tenant_id=tenant_id,
        )

        # =========================================================
        # 6. Create PostgreSQL chunks
        # =========================================================

        document_chunks: list[DocumentChunk] = []

        for chunk in chunks:
            document_chunks.append(
                DocumentChunk(
                    document_id=document_id,
                    tenant_id=tenant_id,
                    knowledge_base_id=knowledge_base_id,
                    chunk_index=chunk.chunk_index,
                    text=chunk.text,
                )
            )

        # =========================================================
        # 7. Persist PostgreSQL chunks
        #
        # flush() assigns UUIDs to DocumentChunk.id.
        # Those IDs will also be used as Qdrant point IDs.
        # =========================================================

        await self.chunk_repository.create_many(
            document_chunks
        )

        # =========================================================
        # 8. Build Qdrant points
        #
        # DocumentChunk.id
        #       =
        # Qdrant point ID
        # =========================================================

        points: list[PointStruct] = (
            self.qdrant_service.build_embedding_points(
                embeddings=embeddings,
                chunk_ids=[
                    chunk.id
                    for chunk in document_chunks
                ],
                tenant_id=tenant_id,
                knowledge_base_id=knowledge_base_id,
                document_id=document_id,
                chunk_indexes=[
                    chunk.chunk_index
                    for chunk in document_chunks
                ],
                texts=[
                    chunk.text
                    for chunk in document_chunks
                ],
            )
        )

        # =========================================================
        # 9. Store all vectors in Qdrant
        # =========================================================

        self.qdrant_service.upsert_embeddings(
            points
        )

        # =========================================================
        # 10. Commit PostgreSQL
        # =========================================================

        await self.session.commit()

        return len(document_chunks)

