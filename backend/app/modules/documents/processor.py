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
        PostgreSQL DocumentChunk
        ↓
        Embeddings
        ↓
        Qdrant
        ↓
        Document READY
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
    ):
        self.session = session

        self.document_repository = DocumentRepository(
            session
        )

        self.chunk_repository = DocumentChunkRepository(
            session
        )

        self.pdf_extractor = (
            pdf_extractor
            or PDFExtractor()
        )

        self.chunker = (
            chunker
            or TextChunker(
                chunk_size=1000,
                chunk_overlap=200,
            )
        )

        self.embedding_service = (
            embedding_service
            or EmbeddingService()
        )

        self.vector_store = (
            vector_store
            or QdrantService()
        )

        self.storage = (
            storage
            or LocalStorage()
        )

    async def process_document(
        self,
        *,
        document_id: UUID,
        tenant_id: UUID,
    ) -> None:

        document = await self.document_repository.get_by_id(
            document_id=document_id,
            tenant_id=tenant_id,
        )

        if document is None:
            raise ValueError(
                "Document not found"
            )

        try:
            # =================================================
            # 1. Mark PROCESSING
            # =================================================

            await self.document_repository.update_status(
                document_id=document_id,
                tenant_id=tenant_id,
                status=DocumentStatus.PROCESSING,
                error_message=None,
            )

            await self.session.commit()

            # =================================================
            # 2. Resolve file
            # =================================================

            file_path = await self.storage.get_path(
                document.storage_key
            )

            # =================================================
            # 3. Extract text
            # =================================================

            text = await self.pdf_extractor.extract_text(
                str(file_path)
            )

            if not text.strip():
                raise ValueError(
                    "No text could be extracted from document"
                )

            # =================================================
            # 4. Chunk
            # =================================================

            chunks = self.chunker.chunk_text(text)

            if not chunks:
                raise ValueError(
                    "Document produced no text chunks"
                )

            # =================================================
            # 5. Remove old PostgreSQL chunks
            # =================================================

            await self.chunk_repository.delete_by_document(
                document_id=document.id,
                tenant_id=tenant_id,
            )

            # =================================================
            # 6. Remove old Qdrant vectors
            #
            # Important for re-processing.
            # =================================================

            await asyncio.to_thread(
                self.vector_store.delete_by_document,
                document_id=document.id,
                tenant_id=tenant_id,
                knowledge_base_id=document.knowledge_base_id,
            )

            # =================================================
            # 7. Create PostgreSQL chunks
            # =================================================

            database_chunks: list[DocumentChunk] = []

            for chunk in chunks:
                database_chunks.append(
                    DocumentChunk(
                        id=uuid4(),
                        document_id=document.id,
                        tenant_id=tenant_id,
                        knowledge_base_id=(
                            document.knowledge_base_id
                        ),
                        chunk_index=chunk.chunk_index,
                        text=chunk.text,
                    )
                )

            await self.chunk_repository.create_many(
                database_chunks
            )

            await self.session.commit()

            # =================================================
            # 8. Generate embeddings
            # =================================================

            chunk_texts = [
                chunk.text
                for chunk in database_chunks
            ]

            embeddings = await asyncio.to_thread(
                self.embedding_service.create_embeddings,
                chunk_texts,
            )

            if len(embeddings) != len(
                database_chunks
            ):
                raise RuntimeError(
                    "Number of embeddings does not match "
                    "number of database chunks"
                )

            # =================================================
            # 9. Build Qdrant points
            #
            # IMPORTANT:
            #
            # database_chunks[index].id
            #             =
            # Qdrant point ID
            # =================================================

            points: list[PointStruct] = (
                self.vector_store.build_embedding_points(
                    embeddings=embeddings,
                    chunk_ids=[
                        chunk.id
                        for chunk in database_chunks
                    ],
                    tenant_id=tenant_id,
                    knowledge_base_id=(
                        document.knowledge_base_id
                    ),
                    document_id=document.id,
                    chunk_indexes=[
                        chunk.chunk_index
                        for chunk in database_chunks
                    ],
                    texts=[
                        chunk.text
                        for chunk in database_chunks
                    ],
                )
            )

            # =================================================
            # 10. Store vectors
            # =================================================

            await asyncio.to_thread(
                self.vector_store.upsert_embeddings,
                points,
            )

            # =================================================
            # 11. Mark READY
            # =================================================

            await self.document_repository.update_status(
                document_id=document.id,
                tenant_id=tenant_id,
                status=DocumentStatus.READY,
                error_message=None,
            )

            await self.session.commit()

        except Exception as exc:
            await self.session.rollback()

            # Best effort cleanup of vectors created during
            # processing.
            try:
                await asyncio.to_thread(
                    self.vector_store.delete_by_document,
                    document_id=document.id,
                    tenant_id=tenant_id,
                    knowledge_base_id=(
                        document.knowledge_base_id
                    ),
                )
            except Exception:
                pass

            await self.document_repository.update_status(
                document_id=document.id,
                tenant_id=tenant_id,
                status=DocumentStatus.FAILED,
                error_message=str(exc),
            )

            await self.session.commit()

            raise