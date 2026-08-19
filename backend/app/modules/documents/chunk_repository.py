from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.documents.chunk_models import (
    DocumentChunk,
)


class DocumentChunkRepository:
    """
    Repository for document chunks.

    Document chunks are tenant-aware and belong to a
    specific document and knowledge base.
    """

    def __init__(
        self,
        session: AsyncSession,
    ) -> None:
        self.session = session

    # =========================================================
    # CREATE MANY
    # =========================================================

    async def create_many(
        self,
        chunks: list[DocumentChunk],
    ) -> None:
        """
        Add multiple chunks to the current transaction.

        The transaction is controlled by the caller.
        """

        if not chunks:
            return

        self.session.add_all(chunks)

        await self.session.flush()

    # =========================================================
    # DELETE BY DOCUMENT
    # =========================================================

    async def delete_by_document(
        self,
        *,
        document_id: UUID,
        tenant_id: UUID,
    ) -> int:
        """
        Delete all PostgreSQL chunks belonging to a document.

        Tenant isolation is enforced.
        """

        result = await self.session.execute(
            delete(DocumentChunk).where(
                DocumentChunk.document_id == document_id,
                DocumentChunk.tenant_id == tenant_id,
            )
        )

        return result.rowcount or 0

    # =========================================================
    # GET BY DOCUMENT
    # =========================================================

    async def get_by_document(
        self,
        *,
        document_id: UUID,
        tenant_id: UUID,
    ) -> list[DocumentChunk]:
        """
        Get all chunks for a document ordered by chunk index.
        """

        result = await self.session.execute(
            select(DocumentChunk)
            .where(
                DocumentChunk.document_id == document_id,
                DocumentChunk.tenant_id == tenant_id,
            )
            .order_by(DocumentChunk.chunk_index.asc())
        )

        return list(result.scalars().all())

    # =========================================================
    # GET BY ID
    # =========================================================

    async def get_by_id(
        self,
        *,
        chunk_id: UUID,
        tenant_id: UUID,
    ) -> DocumentChunk | None:
        """
        Get one chunk by ID within a tenant.
        """

        result = await self.session.execute(
            select(DocumentChunk).where(
                DocumentChunk.id == chunk_id,
                DocumentChunk.tenant_id == tenant_id,
            )
        )

        return result.scalar_one_or_none()
