from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.documents.models import (
    Document,
    DocumentStatus,
)


class DocumentRepository:
    """
    Repository for documents.

    Responsibilities:

        - Create documents
        - Fetch documents
        - Fetch documents by tenant
        - Fetch documents by knowledge base
        - Fetch documents by storage key
        - Update document status
        - Soft-delete documents
        - Restore documents
        - Enforce tenant isolation

    All document queries are tenant-aware.
    """

    def __init__(
        self,
        session: AsyncSession,
    ) -> None:
        self.session = session

    # =========================================================
    # CREATE
    # =========================================================

    async def create(
        self,
        document: Document,
    ) -> Document:
        """
        Create a new document.
        """

        self.session.add(document)

        await self.session.flush()

        return document

    # =========================================================
    # GET BY ID
    # =========================================================

    async def get_by_id(
        self,
        *,
        document_id: UUID,
        tenant_id: UUID,
    ) -> Document | None:
        """
        Get an active document by ID.

        Soft-deleted documents are ignored.
        """

        result = await self.session.execute(
            select(Document).where(
                Document.id == document_id,
                Document.tenant_id == tenant_id,
                Document.deleted_at.is_(None),
            )
        )

        return result.scalar_one_or_none()

    # =========================================================
    # GET BY TENANT
    # =========================================================

    async def get_by_tenant(
        self,
        tenant_id: UUID,
    ) -> list[Document]:
        """
        Get all active documents belonging to a tenant.

        Results are ordered newest first.
        """

        result = await self.session.execute(
            select(Document)
            .where(
                Document.tenant_id == tenant_id,
                Document.deleted_at.is_(None),
            )
            .order_by(Document.created_at.desc())
        )

        return list(result.scalars().all())

    # =========================================================
    # GET BY STORAGE KEY
    # =========================================================

    async def get_by_storage_key(
        self,
        *,
        storage_key: str,
        tenant_id: UUID,
    ) -> Document | None:
        """
        Get an active document by storage key.
        """

        result = await self.session.execute(
            select(Document).where(
                Document.storage_key == storage_key,
                Document.tenant_id == tenant_id,
                Document.deleted_at.is_(None),
            )
        )

        return result.scalar_one_or_none()

    # =========================================================
    # GET BY KNOWLEDGE BASE
    # =========================================================

    async def get_by_knowledge_base(
        self,
        *,
        knowledge_base_id: UUID,
        tenant_id: UUID,
    ) -> list[Document]:
        """
        Get all active documents belonging to a knowledge base.

        Tenant isolation is enforced.
        """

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

    # =========================================================
    # UPDATE STATUS
    # =========================================================

    async def update_status(
        self,
        *,
        document_id: UUID,
        tenant_id: UUID,
        status: DocumentStatus,
        error_message: str | None = None,
    ) -> Document | None:
        """
        Update document processing status.

        The document must:

            - belong to the tenant
            - not be soft-deleted
        """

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
        document.updated_at = datetime.now(UTC)

        await self.session.flush()

        return document

    # =========================================================
    # SOFT DELETE
    # =========================================================

    async def soft_delete(
        self,
        *,
        document_id: UUID,
        tenant_id: UUID,
    ) -> Document | None:
        """
        Soft-delete a document.

        The database row and physical file remain.
        """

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

        now = datetime.now(UTC)

        document.deleted_at = now
        document.updated_at = now

        await self.session.flush()

        return document

    # =========================================================
    # RESTORE
    # =========================================================

    async def restore(
        self,
        *,
        document_id: UUID,
        tenant_id: UUID,
    ) -> Document | None:
        """
        Restore a soft-deleted document.
        """

        result = await self.session.execute(
            select(Document).where(
                Document.id == document_id,
                Document.tenant_id == tenant_id,
            )
        )

        document = result.scalar_one_or_none()

        if document is None:
            return None

        if document.deleted_at is None:
            return document

        document.deleted_at = None
        document.updated_at = datetime.now(UTC)

        await self.session.flush()

        return document
