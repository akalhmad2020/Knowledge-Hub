import asyncio
from pathlib import Path
from uuid import UUID

from app.infrastructure.vector_store.qdrant import QdrantService
from app.infrastructure.database.session import AsyncSessionLocal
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

        repository = DocumentRepository(session)

        document = await repository.get_by_id(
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

        processor = DocumentProcessor(
            session=session,
        )

        print()
        print("Starting processing...")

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

        # --------------------------------------------------
        # Verify PostgreSQL status
        # --------------------------------------------------

        document = await repository.get_by_id(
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

        # --------------------------------------------------
        # Verify Qdrant
        # --------------------------------------------------

        qdrant = QdrantService()

        count = await asyncio.to_thread(
            qdrant.count
        )

        print()
        print("Qdrant:")
        print(f"  Total vectors: {count}")

        assert count >= 14

        print()
        print("=" * 80)
        print("DOCUMENT PROCESSING PIPELINE: PASSED")
        print("=" * 80)


if __name__ == "__main__":
    asyncio.run(main())