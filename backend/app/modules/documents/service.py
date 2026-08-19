from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.storage.local_storage import LocalStorage
from app.modules.documents.models import (
    Document,
    DocumentStatus,
)
from app.modules.documents.processor import DocumentProcessor
from app.modules.documents.repository import DocumentRepository
from app.modules.knowledge_bases.repository import (
    KnowledgeBaseRepository,
)


class DocumentService:
    """
    Service layer for document management.

    Responsibilities:

        - Create documents
        - Upload documents
        - Store document files
        - Retrieve documents
        - Retrieve documents by knowledge base
        - Start document processing
        - Update document status
        - Soft-delete documents
        - Restore documents
        - Enforce tenant isolation

    Actual document processing is delegated to
    DocumentProcessor.
    """

    def __init__(
        self,
        session: AsyncSession,
        *,
        storage: LocalStorage | None = None,
        processor: DocumentProcessor | None = None,
    ) -> None:
        self.session = session

        self.repository = DocumentRepository(session)

        self.knowledge_base_repository = KnowledgeBaseRepository(session)

        self.storage = storage or LocalStorage()

        self.processor = processor or DocumentProcessor(session)

    # =========================================================
    # CREATE DOCUMENT
    # =========================================================

    async def create_document(
        self,
        *,
        tenant_id: UUID,
        knowledge_base_id: UUID,
        uploaded_by: UUID,
        filename: str,
        storage_key: str,
        content_type: str,
        file_size: int,
    ) -> Document:
        """
        Create a document database record.

        File storage is handled separately by
        upload_document().
        """

        knowledge_base = await self.knowledge_base_repository.get_by_id(
            knowledge_base_id=knowledge_base_id,
            tenant_id=tenant_id,
        )

        if knowledge_base is None:
            raise ValueError("Knowledge base not found")

        if not storage_key:
            raise ValueError("Storage key cannot be empty")

        if not filename:
            raise ValueError("Filename cannot be empty")

        if file_size < 0:
            raise ValueError("File size cannot be negative")

        document = Document(
            id=uuid4(),
            tenant_id=tenant_id,
            knowledge_base_id=knowledge_base_id,
            uploaded_by=uploaded_by,
            filename=filename,
            storage_key=storage_key,
            content_type=content_type,
            file_size=file_size,
            status=DocumentStatus.UPLOADED,
            error_message=None,
        )

        document = await self.repository.create(document)

        await self.session.commit()

        return document

    # =========================================================
    # GET DOCUMENT
    # =========================================================

    async def get_document(
        self,
        *,
        tenant_id: UUID,
        document_id: UUID,
    ) -> Document | None:
        """
        Get an active document belonging to a tenant.
        """

        return await self.repository.get_by_id(
            document_id=document_id,
            tenant_id=tenant_id,
        )

    # =========================================================
    # GET DOCUMENTS BY TENANT
    # =========================================================

    async def get_documents_by_tenant(
        self,
        *,
        tenant_id: UUID,
    ) -> list[Document]:
        """
        Get all active documents belonging to a tenant.
        """

        return await self.repository.get_by_tenant(tenant_id)

    # =========================================================
    # GET DOCUMENTS BY KNOWLEDGE BASE
    # =========================================================

    async def get_documents_by_knowledge_base(
        self,
        *,
        tenant_id: UUID,
        knowledge_base_id: UUID,
    ) -> list[Document]:
        """
        Get all active documents in a knowledge base.

        The knowledge base must belong to the tenant.
        """

        knowledge_base = await self.knowledge_base_repository.get_by_id(
            knowledge_base_id=knowledge_base_id,
            tenant_id=tenant_id,
        )

        if knowledge_base is None:
            raise ValueError("Knowledge base not found")

        return await self.repository.get_by_knowledge_base(
            knowledge_base_id=knowledge_base_id,
            tenant_id=tenant_id,
        )

    # =========================================================
    # UPLOAD DOCUMENT
    # =========================================================

    async def upload_document(
        self,
        *,
        tenant_id: UUID,
        knowledge_base_id: UUID,
        uploaded_by: UUID,
        filename: str,
        content_type: str,
        file_content: bytes,
    ) -> Document:
        """
        Store a document file and create its database record.

        The file is written before the DB record is created.

        If DB creation fails, the physical file is removed.
        """

        knowledge_base = await self.knowledge_base_repository.get_by_id(
            knowledge_base_id=knowledge_base_id,
            tenant_id=tenant_id,
        )

        if knowledge_base is None:
            raise ValueError("Knowledge base not found")

        if not filename:
            raise ValueError("Filename cannot be empty")

        if not file_content:
            raise ValueError("File content cannot be empty")

        document_id = uuid4()

        extension = Path(filename).suffix

        if not extension:
            raise ValueError("File extension cannot be empty")

        storage_key = await self.storage.save(
            file_content=file_content,
            tenant_id=tenant_id,
            knowledge_base_id=knowledge_base_id,
            document_id=document_id,
            extension=extension,
        )

        document = Document(
            id=document_id,
            tenant_id=tenant_id,
            knowledge_base_id=knowledge_base_id,
            uploaded_by=uploaded_by,
            filename=filename,
            storage_key=storage_key,
            content_type=content_type,
            file_size=len(file_content),
            status=DocumentStatus.UPLOADED,
            error_message=None,
        )

        try:
            document = await self.repository.create(document)

            await self.session.commit()

        except Exception:
            await self.session.rollback()

            try:
                await self.storage.delete(storage_key)
            except Exception:
                pass

            raise

        return document

    # =========================================================
    # PROCESS DOCUMENT
    # =========================================================

    async def process_document(
        self,
        *,
        tenant_id: UUID,
        document_id: UUID,
    ) -> None:
        """
        Process a document completely.

        Delegates the actual pipeline to DocumentProcessor.

        On success:
            Document -> READY

        On failure:
            Document -> FAILED
            Exception is propagated.
        """

        document = await self.repository.get_by_id(
            document_id=document_id,
            tenant_id=tenant_id,
        )

        if document is None:
            raise ValueError("Document not found")

        await self.processor.process_document(
            document_id=document_id,
            tenant_id=tenant_id,
        )

    # =========================================================
    # EXTRACT DOCUMENT TEXT
    # =========================================================

    async def extract_document_text(
        self,
        *,
        tenant_id: UUID,
        document_id: UUID,
    ) -> str:
        """
        Extract text from a PDF without modifying the
        document processing state.

        This method is intentionally separate from the full
        RAG processing pipeline.
        """

        document = await self.repository.get_by_id(
            document_id=document_id,
            tenant_id=tenant_id,
        )

        if document is None:
            raise ValueError("Document not found")

        file_path = await self.storage.get_path(document.storage_key)

        # Import locally to avoid making DocumentService
        # responsible for processor internals.
        from app.infrastructure.pdf.extractor import (
            PDFExtractor,
        )

        extractor = PDFExtractor()

        text = await extractor.extract_text(str(file_path))

        if not text.strip():
            raise ValueError("No text could be extracted from document")

        return text

    # =========================================================
    # UPDATE STATUS
    # =========================================================

    async def update_status(
        self,
        *,
        tenant_id: UUID,
        document_id: UUID,
        status: DocumentStatus,
        error_message: str | None = None,
    ) -> Document | None:
        """
        Update document processing status.
        """

        document = await self.repository.update_status(
            document_id=document_id,
            tenant_id=tenant_id,
            status=status,
            error_message=error_message,
        )

        if document is not None:
            await self.session.commit()

        return document

    # =========================================================
    # DELETE DOCUMENT
    # =========================================================

    async def delete_document(
        self,
        *,
        tenant_id: UUID,
        document_id: UUID,
    ) -> Document | None:
        """
        Soft-delete a document.

        The database record and physical file are kept.
        """

        document = await self.repository.soft_delete(
            document_id=document_id,
            tenant_id=tenant_id,
        )

        if document is None:
            return None

        await self.session.commit()

        return document

    # =========================================================
    # RESTORE DOCUMENT
    # =========================================================

    async def restore_document(
        self,
        *,
        tenant_id: UUID,
        document_id: UUID,
    ) -> Document | None:
        """
        Restore a soft-deleted document.
        """

        document = await self.repository.restore(
            document_id=document_id,
            tenant_id=tenant_id,
        )

        if document is None:
            return None

        await self.session.commit()

        return document
