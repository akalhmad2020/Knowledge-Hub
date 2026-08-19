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
    print("DOCUMENT RE-PROCESSING TEST")
    print("=" * 80)

    async with AsyncSessionLocal() as session:
        document_repository = DocumentRepository(session)
        chunk_repository = DocumentChunkRepository(session)
        qdrant = QdrantService()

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
        print(
            f"  Knowledge Base: "
            f"{document.knowledge_base_id}"
        )

        # =====================================================
        # 2. Measure state BEFORE re-processing
        # =====================================================

        chunks_before = await chunk_repository.get_by_document(
            document_id=DOCUMENT_ID,
            tenant_id=TENANT_ID,
        )

        postgres_count_before = len(chunks_before)

        qdrant_count_before = await asyncio.to_thread(
            qdrant.count_by_document,
            document_id=DOCUMENT_ID,
            tenant_id=TENANT_ID,
            knowledge_base_id=document.knowledge_base_id,
        )

        print()
        print("Before re-processing:")
        print(
            f"  PostgreSQL chunks: "
            f"{postgres_count_before}"
        )
        print(
            f"  Qdrant vectors: "
            f"{qdrant_count_before}"
        )

        assert postgres_count_before > 0
        assert qdrant_count_before > 0
        assert postgres_count_before == qdrant_count_before

        # =====================================================
        # 3. Save old chunk IDs
        #
        # Re-processing should create new DocumentChunk
        # records with new IDs.
        # =====================================================

        old_chunk_ids = {
            chunk.id
            for chunk in chunks_before
        }

        # =====================================================
        # 4. Re-process document
        # =====================================================

        print()
        print("Starting re-processing...")

        processor = DocumentProcessor(
            session=session,
        )

        try:
            await processor.process_document(
                document_id=DOCUMENT_ID,
                tenant_id=TENANT_ID,
            )

        except Exception as exc:
            print()
            print("Re-processing failed:")
            print(exc)
            raise

        # =====================================================
        # 5. Verify document status
        # =====================================================

        document = await document_repository.get_by_id(
            document_id=DOCUMENT_ID,
            tenant_id=TENANT_ID,
        )

        if document is None:
            raise RuntimeError(
                "Document disappeared after re-processing"
            )

        print()
        print("Final document status:")
        print(f"  {document.status}")

        assert document.status == DocumentStatus.READY

        # =====================================================
        # 6. Measure state AFTER re-processing
        # =====================================================

        chunks_after = await chunk_repository.get_by_document(
            document_id=DOCUMENT_ID,
            tenant_id=TENANT_ID,
        )

        postgres_count_after = len(chunks_after)

        qdrant_count_after = await asyncio.to_thread(
            qdrant.count_by_document,
            document_id=DOCUMENT_ID,
            tenant_id=TENANT_ID,
            knowledge_base_id=document.knowledge_base_id,
        )

        print()
        print("After re-processing:")
        print(
            f"  PostgreSQL chunks: "
            f"{postgres_count_after}"
        )
        print(
            f"  Qdrant vectors: "
            f"{qdrant_count_after}"
        )

        # =====================================================
        # 7. Verify no duplication
        # =====================================================

        assert postgres_count_after == postgres_count_before

        assert qdrant_count_after == qdrant_count_before

        print()
        print("No duplication:")
        print(
            "  PostgreSQL chunk count unchanged"
        )
        print(
            "  Qdrant vector count unchanged"
        )

        # =====================================================
        # 8. Verify new chunk IDs
        #
        # Because the processor creates DocumentChunk
        # instances using uuid4(), re-processing should
        # generate new chunk IDs.
        # =====================================================

        new_chunk_ids = {
            chunk.id
            for chunk in chunks_after
        }

        assert old_chunk_ids.isdisjoint(
            new_chunk_ids
        )

        print()
        print("Chunk replacement:")
        print(
            "  Old chunk IDs were replaced"
        )
        print(
            "  No old PostgreSQL chunk IDs remain"
        )

        # =====================================================
        # 9. Verify chunk indexes
        # =====================================================

        chunk_indexes = [
            chunk.chunk_index
            for chunk in chunks_after
        ]

        expected_indexes = list(
            range(postgres_count_after)
        )

        assert chunk_indexes == expected_indexes

        print()
        print("Chunk ordering:")
        print(
            f"  {chunk_indexes[0]} "
            f"→ {chunk_indexes[-1]}"
        )

        # =====================================================
        # 10. Final consistency check
        # =====================================================

        assert postgres_count_after == qdrant_count_after

        print()
        print("Final consistency:")
        print(
            "  PostgreSQL chunks == Qdrant vectors"
        )

        # =====================================================
        # 11. Summary
        # =====================================================

        print()
        print("Re-processing summary:")
        print(
            f"  Before PostgreSQL chunks: "
            f"{postgres_count_before}"
        )
        print(
            f"  After PostgreSQL chunks:  "
            f"{postgres_count_after}"
        )
        print(
            f"  Before Qdrant vectors:    "
            f"{qdrant_count_before}"
        )
        print(
            f"  After Qdrant vectors:     "
            f"{qdrant_count_after}"
        )
        print(
            f"  Final document status:    "
            f"{document.status}"
        )

        print()
        print("=" * 80)
        print("DOCUMENT RE-PROCESSING TEST: PASSED")
        print("=" * 80)


if __name__ == "__main__":
    asyncio.run(main())