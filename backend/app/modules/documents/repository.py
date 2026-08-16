from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.documents.models import Document


class DocumentRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_id(
        self,
        document_id: UUID,
        tenant_id: UUID,
    ) -> Document | None:
        result = await self.session.execute(
            select(Document).where(
                Document.id == document_id,
                Document.tenant_id == tenant_id,
                Document.deleted_at.is_(None),
            )
        )

        return result.scalar_one_or_none()

    async def get_by_knowledge_base(
        self,
        knowledge_base_id: UUID,
        tenant_id: UUID,
    ) -> list[Document]:
        result = await self.session.execute(
            select(Document)
            .where(
                Document.knowledge_base_id == knowledge_base_id,
                Document.tenant_id == tenant_id,
                Document.deleted_at.is_(None),
            )
            .order_by(Document.created_at.desc())
        )

        return list(result.scalars().all())

    async def get_by_tenant(
        self,
        tenant_id: UUID,
    ) -> list[Document]:
        result = await self.session.execute(
            select(Document)
            .where(
                Document.tenant_id == tenant_id,
                Document.deleted_at.is_(None),
            )
            .order_by(Document.created_at.desc())
        )

        return list(result.scalars().all())

    async def create(
        self,
        document: Document,
    ) -> Document:
        self.session.add(document)

        await self.session.flush()

        return document

    async def update_status(
        self,
        document_id: UUID,
        tenant_id: UUID,
        status: str,
        error_message: str | None = None,
    ) -> Document | None:
        result = await self.session.execute(
            select(Document).where(
                Document.id == document_id,
                Document.tenant_id == tenant_id,
                Document.deleted_at.is_(None),
            )
        )

        document = result.scalar_one_or_none()

        if document is None:
            return None

        document.status = status
        document.error_message = error_message

        await self.session.flush()

        return document