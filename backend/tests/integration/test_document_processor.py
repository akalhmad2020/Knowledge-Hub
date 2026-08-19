import asyncio
from uuid import UUID

from app.infrastructure.database.session import AsyncSessionLocal
from app.infrastructure.vector_store.qdrant import QdrantService
from app.modules.documents.chunk_repository import DocumentChunkRepository
from app.modules.documents.models import DocumentStatus
from app.modules.documents.processor import DocumentProcessor
from app.modules.documents.repository import DocumentRepository

DOCUMENT_ID = UUID(
    "a1709fb2-6276-4952-a279-6ebcc9bf4644"
)

TENANT_ID = UUID(
    "a750a086-4e2f-4176-8485-c56281c9a6e0"
)


async def main() -> None:
    print("=" * 80)
    print("DOCUMENT PROCESSING PIPELINE")
    print("=" * 80)

    async with AsyncSessionLocal() as session:
        document_repository = DocumentRepository(session)
        chunk_repository = DocumentChunkRepository(session)

        # =====================================================
        # 1. Get document
        # =====================================================

        document = await document_repository.get_by_id(
            document_id=DOCUMENT_ID,
            tenant_id=TENANT_ID,
        )

        if document is None:
            raise RuntimeError(
                "Document not found"
            )

        print()
        print("Document:")
        print(f"  ID: {document.id}")
        print(f"  Filename: {document.filename}")
        print(f"  Status: {document.status}")
        print(f"  Storage: {document.storage_key}")
        print(
            f"  Knowledge Base: "
            f"{document.knowledge_base_id}"
        )

        # =====================================================
        # 2. Create processor
        # =====================================================

        processor = DocumentProcessor(
            session=session,
        )

        print()
        print("Starting processing...")

        # =====================================================
        # 3. Process document
        # =====================================================

        try:
            await processor.process_document(
                document_id=DOCUMENT_ID,
                tenant_id=TENANT_ID,
            )

        except Exception as exc:
            print()
            print("Processing failed:")
            print(exc)
            raise

        # =====================================================
        # 4. Verify PostgreSQL document status
        # =====================================================

        document = await document_repository.get_by_id(
            document_id=DOCUMENT_ID,
            tenant_id=TENANT_ID,
        )

        if document is None:
            raise RuntimeError(
                "Document disappeared after processing"
            )

        print()
        print("Final document status:")
        print(f"  {document.status}")

        assert document.status == DocumentStatus.READY

        # =====================================================
        # 5. Verify PostgreSQL chunks
        # =====================================================

        database_chunks = await chunk_repository.get_by_document(
            document_id=DOCUMENT_ID,
            tenant_id=TENANT_ID,
        )

        database_chunk_count = len(database_chunks)

        print()
        print("PostgreSQL:")
        print(
            f"  Document chunks: "
            f"{database_chunk_count}"
        )

        assert database_chunk_count > 0

        # =====================================================
        # 6. Verify chunk ordering
        # =====================================================

        chunk_indexes = [
            chunk.chunk_index
            for chunk in database_chunks
        ]

        expected_indexes = list(
            range(database_chunk_count)
        )

        assert chunk_indexes == expected_indexes

        print(
            "  Chunk indexes: "
            f"0 → {database_chunk_count - 1}"
        )

        # =====================================================
        # 7. Verify Qdrant
        #
        # IMPORTANT:
        # qdrant.count() counts ALL vectors in the
        # collection.
        #
        # We need vectors belonging only to this document.
        # =====================================================

        qdrant = QdrantService()

        document_vector_count = await asyncio.to_thread(
            qdrant.count_by_document,
            document_id=DOCUMENT_ID,
            tenant_id=TENANT_ID,
            knowledge_base_id=document.knowledge_base_id,
        )

        print()
        print("Qdrant:")
        print(
            f"  Vectors for this document: "
            f"{document_vector_count}"
        )

        assert document_vector_count > 0

        # =====================================================
        # 8. Verify PostgreSQL ↔ Qdrant consistency
        # =====================================================

        assert database_chunk_count == document_vector_count

        print()
        print("Consistency:")
        print(
            "  PostgreSQL chunks == Qdrant vectors"
        )

        # =====================================================
        # 9. Final verification
        # =====================================================

        print()
        print("Verification summary:")
        print(
            f"  Document status: "
            f"{document.status}"
        )
        print(
            f"  PostgreSQL chunks: "
            f"{database_chunk_count}"
        )
        print(
            f"  Qdrant vectors: "
            f"{document_vector_count}"
        )

        print()
        print("=" * 80)
        print("DOCUMENT PROCESSING PIPELINE: PASSED")
        print("=" * 80)


if __name__ == "__main__":
    asyncio.run(main())