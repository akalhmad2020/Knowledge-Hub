from pathlib import Path
from uuid import UUID

import pytest

from app.infrastructure.chunking.chunker import TextChunker
from app.infrastructure.database.session import AsyncSessionLocal
from app.infrastructure.embeddings.service import EmbeddingService
from app.infrastructure.pdf.extractor import PDFExtractor
from app.infrastructure.vector_store.qdrant import QdrantService
from app.modules.documents.chunk_repository import DocumentChunkRepository
from app.modules.documents.ingestion import DocumentIngestionService


PROJECT_ROOT = Path(__file__).resolve().parents[3]

DOCUMENT_ID = UUID(
    "a1709fb2-6276-4952-a279-6ebcc9bf4644"
)

TENANT_ID = UUID(
    "a750a086-4e2f-4176-8485-c56281c9a6e0"
)

KNOWLEDGE_BASE_ID = UUID(
    "91c0400a-06d5-4d40-b9b8-b825d0bfbb7b"
)


@pytest.mark.asyncio
async def test_pdf_ingestion_pipeline() -> None:
    # =========================================================
    # 1. PDF path
    # =========================================================

    file_path = (
        PROJECT_ROOT
        / "storage"
        / "tenants"
        / str(TENANT_ID)
        / "knowledge-bases"
        / str(KNOWLEDGE_BASE_ID)
        / f"{DOCUMENT_ID}.pdf"
    )

    assert file_path.exists(), (
        f"PDF not found: {file_path}"
    )

    assert file_path.stat().st_size > 0, (
        "PDF file is empty"
    )

    # =========================================================
    # 2. Database session
    # =========================================================

    async with AsyncSessionLocal() as session:
        # =====================================================
        # 3. Infrastructure services
        # =====================================================

        extractor = PDFExtractor()

        chunker = TextChunker(
            chunk_size=1000,
            chunk_overlap=200,
        )

        embedding_service = EmbeddingService()

        qdrant_service = QdrantService()

        # =====================================================
        # 4. Ingestion service
        # =====================================================

        ingestion_service = DocumentIngestionService(
            session=session,
            extractor=extractor,
            chunker=chunker,
            embedding_service=embedding_service,
            qdrant_service=qdrant_service,
        )

        # =====================================================
        # 5. Run complete ingestion pipeline
        #
        # PDF
        #   ↓
        # Extraction
        #   ↓
        # Chunking
        #   ↓
        # PostgreSQL
        #   ↓
        # Embedding
        #   ↓
        # Qdrant
        # =====================================================

        chunks_count = (
            await ingestion_service.ingest_document(
                document_id=DOCUMENT_ID,
                tenant_id=TENANT_ID,
                knowledge_base_id=KNOWLEDGE_BASE_ID,
                file_path=file_path,
            )
        )

        assert chunks_count > 0

        # =====================================================
        # 6. Verify PostgreSQL chunks
        # =====================================================

        chunk_repository = DocumentChunkRepository(
            session
        )

        db_chunks = (
            await chunk_repository.get_by_document(
                document_id=DOCUMENT_ID,
                tenant_id=TENANT_ID,
            )
        )

        assert len(db_chunks) == chunks_count

        # =====================================================
        # 7. Verify chunk ordering
        # =====================================================

        chunk_indexes = [
            chunk.chunk_index
            for chunk in db_chunks
        ]

        assert chunk_indexes == list(
            range(chunks_count)
        )

        # =====================================================
        # 8. Verify chunk content
        # =====================================================

        assert all(
            chunk.text and chunk.text.strip()
            for chunk in db_chunks
        )

        # =====================================================
        # 9. Verify Qdrant
        # =====================================================

        total_points = qdrant_service.count()

        assert total_points >= chunks_count

        # =====================================================
        # 10. Verify vector retrieval
        #
        # Use the first chunk as a query and make sure
        # Qdrant can retrieve vectors belonging to the
        # correct tenant and knowledge base.
        # =====================================================

        first_chunk = db_chunks[0]

        query_embedding = (
            embedding_service.create_embedding(
                first_chunk.text
            )
        )

        results = qdrant_service.search(
            query_embedding,
            tenant_id=TENANT_ID,
            knowledge_base_id=KNOWLEDGE_BASE_ID,
            limit=5,
        )

        assert results

        # =====================================================
        # 11. Verify Qdrant payload
        # =====================================================

        first_result = results[0]

        assert first_result.payload is not None

        payload = first_result.payload

        assert payload["tenant_id"] == str(
            TENANT_ID
        )

        assert payload["knowledge_base_id"] == str(
            KNOWLEDGE_BASE_ID
        )

        assert payload["document_id"] == str(
            DOCUMENT_ID
        )

        assert payload["text"]

        assert isinstance(
            payload["chunk_index"],
            int,
        )

        # =====================================================
        # 12. Verify similarity result
        # =====================================================

        assert first_result.score >= 0.0

        # =====================================================
        # FINAL
        # =====================================================

        print()
        print("=" * 80)
        print(
            "PDF → Extraction → Chunking → "
            "PostgreSQL → Embedding → Qdrant → Retrieval"
        )
        print("PIPELINE: PASSED")
        print("=" * 80)