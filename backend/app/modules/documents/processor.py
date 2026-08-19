import asyncio
from uuid import UUID, uuid4

from qdrant_client.models import PointStruct
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.chunking.chunker import TextChunker
from app.infrastructure.embeddings.service import EmbeddingService
from app.infrastructure.pdf.extractor import PDFExtractor
from app.infrastructure.storage.local_storage import LocalStorage
from app.infrastructure.vector_store.qdrant import QdrantService
from app.modules.documents.chunk_models import DocumentChunk
from app.modules.documents.chunk_repository import DocumentChunkRepository
from app.modules.documents.models import DocumentStatus
from app.modules.documents.repository import DocumentRepository


class DocumentProcessor:
    """
    Orchestrates the complete document processing pipeline.

    Pipeline:

        PDF
        ↓
        Text extraction
        ↓
        Chunking
        ↓
        Embeddings
        ↓
        PostgreSQL DocumentChunk
        ↓
        Qdrant
        ↓
        Document READY

    Processing state:

        UPLOADED
            ↓
        PROCESSING
            ↓
        READY

    On failure:

        PROCESSING
            ↓
        FAILED

    PostgreSQL remains the canonical source for document chunks.
    Qdrant contains the searchable vector representation.
    """

    def __init__(
        self,
        session: AsyncSession,
        *,
        pdf_extractor: PDFExtractor | None = None,
        chunker: TextChunker | None = None,
        embedding_service: EmbeddingService | None = None,
        vector_store: QdrantService | None = None,
        storage: LocalStorage | None = None,
    ) -> None:
        self.session = session

        self.document_repository = DocumentRepository(session)

        self.chunk_repository = DocumentChunkRepository(session)

        self.pdf_extractor = pdf_extractor or PDFExtractor()

        self.chunker = chunker or TextChunker(
            chunk_size=1000,
            chunk_overlap=200,
        )

        self.embedding_service = embedding_service or EmbeddingService()

        self.vector_store = vector_store or QdrantService()

        self.storage = storage or LocalStorage()

    async def process_document(
        self,
        *,
        document_id: UUID,
        tenant_id: UUID,
    ) -> None:
        """
        Process one document completely.

        On success:
            Document -> READY

        On failure:
            Document -> FAILED
            Exception is re-raised.

        Important transaction behavior:

        1. PROCESSING is committed first.
        2. Chunks are not committed until the entire processing
           pipeline succeeds.
        3. If processing fails, the chunk transaction is rolled back.
        4. FAILED status is then persisted in a new transaction.
        """

        # =====================================================
        # 1. Get document
        # =====================================================

        document = await self.document_repository.get_by_id(
            document_id=document_id,
            tenant_id=tenant_id,
        )

        if document is None:
            raise ValueError("Document not found")

        try:
            # =================================================
            # 2. Mark PROCESSING
            # =================================================

            updated_document = await self.document_repository.update_status(
                document_id=document.id,
                tenant_id=tenant_id,
                status=DocumentStatus.PROCESSING,
                error_message=None,
            )

            if updated_document is None:
                raise ValueError("Document not found")

            await self.session.commit()

            # =================================================
            # 3. Resolve file
            # =================================================

            file_path = await self.storage.get_path(document.storage_key)

            # =================================================
            # 4. Extract text
            # =================================================

            text = await self.pdf_extractor.extract_text(str(file_path))

            if not text.strip():
                raise ValueError("No text could be extracted from document")

            # =================================================
            # 5. Chunk
            # =================================================

            chunks = self.chunker.chunk_text(text)

            if not chunks:
                raise ValueError("Document produced no text chunks")

            # =================================================
            # 6. Generate embeddings
            # =================================================

            chunk_texts = [chunk.text for chunk in chunks]

            embeddings = await asyncio.to_thread(
                self.embedding_service.create_embeddings,
                chunk_texts,
            )

            if len(embeddings) != len(chunks):
                raise RuntimeError("Number of embeddings does not match number of text chunks")

            # =================================================
            # 7. Remove old PostgreSQL chunks
            #
            # Safe re-processing.
            # =================================================

            await self.chunk_repository.delete_by_document(
                document_id=document.id,
                tenant_id=tenant_id,
            )

            # =================================================
            # 8. Remove old Qdrant vectors
            #
            # This prevents stale vectors during re-processing.
            # =================================================

            await asyncio.to_thread(
                self.vector_store.delete_by_document,
                document_id=document.id,
                tenant_id=tenant_id,
                knowledge_base_id=document.knowledge_base_id,
            )

            # =================================================
            # 9. Create PostgreSQL chunks
            # =================================================

            database_chunks: list[DocumentChunk] = []

            for chunk in chunks:
                database_chunks.append(
                    DocumentChunk(
                        id=uuid4(),
                        document_id=document.id,
                        tenant_id=tenant_id,
                        knowledge_base_id=(document.knowledge_base_id),
                        chunk_index=chunk.chunk_index,
                        text=chunk.text,
                    )
                )

            await self.chunk_repository.create_many(database_chunks)

            # =================================================
            # 10. Build Qdrant points
            # =================================================

            points: list[PointStruct] = self.vector_store.build_embedding_points(
                embeddings=embeddings,
                chunk_ids=[chunk.id for chunk in database_chunks],
                tenant_id=tenant_id,
                knowledge_base_id=(document.knowledge_base_id),
                document_id=document.id,
                chunk_indexes=[chunk.chunk_index for chunk in database_chunks],
                texts=[chunk.text for chunk in database_chunks],
            )

            # =================================================
            # 11. Store vectors in Qdrant
            # =================================================

            await asyncio.to_thread(
                self.vector_store.upsert_embeddings,
                points,
            )

            # =================================================
            # 12. Mark READY
            # =================================================

            updated_document = await self.document_repository.update_status(
                document_id=document.id,
                tenant_id=tenant_id,
                status=DocumentStatus.READY,
                error_message=None,
            )

            if updated_document is None:
                raise RuntimeError("Document disappeared while processing")

            # =================================================
            # 13. Commit chunks + READY together
            # =================================================

            await self.session.commit()

        except Exception as exc:
            # =================================================
            # Failure handling
            # =================================================

            await self.session.rollback()

            # -------------------------------------------------
            # Best-effort Qdrant cleanup
            #
            # Important because Qdrant is outside the DB
            # transaction.
            # -------------------------------------------------

            try:
                await asyncio.to_thread(
                    self.vector_store.delete_by_document,
                    document_id=document.id,
                    tenant_id=tenant_id,
                    knowledge_base_id=(document.knowledge_base_id),
                )
            except Exception:
                pass

            # -------------------------------------------------
            # Mark document FAILED
            #
            # This happens in a fresh transaction after rollback.
            # -------------------------------------------------

            try:
                failed_document = await self.document_repository.update_status(
                    document_id=document.id,
                    tenant_id=tenant_id,
                    status=DocumentStatus.FAILED,
                    error_message=str(exc),
                )

                if failed_document is not None:
                    await self.session.commit()
                else:
                    await self.session.rollback()

            except Exception:
                await self.session.rollback()

            # -------------------------------------------------
            # Do not swallow the original exception.
            # -------------------------------------------------

            raise
