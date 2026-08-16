from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.documents.chunk_models import DocumentChunk


class DocumentChunkRepository:

    def __init__(
        self,
        session: AsyncSession,
    ):
        self.session = session

    async def create_many(
        self,
        chunks: list[DocumentChunk],
    ) -> None:

        if not chunks:
            return

        self.session.add_all(chunks)

        await self.session.flush()

    async def delete_by_document(
        self,
        *,
        document_id: UUID,
        tenant_id: UUID,
    ) -> int:

        result = await self.session.execute(
            delete(DocumentChunk).where(
                DocumentChunk.document_id == document_id,
                DocumentChunk.tenant_id == tenant_id,
            )
        )

        return result.rowcount or 0

    async def get_by_document(
        self,
        *,
        document_id: UUID,
        tenant_id: UUID,
    ) -> list[DocumentChunk]:

        result = await self.session.execute(
            select(DocumentChunk)
            .where(
                DocumentChunk.document_id == document_id,
                DocumentChunk.tenant_id == tenant_id,
            )
            .order_by(
                DocumentChunk.chunk_index.asc()
            )
        )

        return list(
            result.scalars().all()
        )

    async def get_by_id(
        self,
        *,
        chunk_id: UUID,
        tenant_id: UUID,
    ) -> DocumentChunk | None:

        result = await self.session.execute(
            select(DocumentChunk).where(
                DocumentChunk.id == chunk_id,
                DocumentChunk.tenant_id == tenant_id,
            )
        )

        return result.scalar_one_or_none()