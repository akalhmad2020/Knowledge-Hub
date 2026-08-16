from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.pdf.extractor import PDFExtractor
from app.infrastructure.storage.local_storage import LocalStorage
from app.modules.documents.models import Document
from app.modules.documents.repository import DocumentRepository
from app.modules.knowledge_bases.repository import KnowledgeBaseRepository

# تأكد من استيراد PDFExtractor من المسار الصحيح لديك في المشروع، على سبيل المثال:
# from app.infrastructure.extractors.pdf_extractor import PDFExtractor


class DocumentService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = DocumentRepository(session)
        self.pdf_extractor = PDFExtractor()
        self.knowledge_base_repository = KnowledgeBaseRepository(session)
        self.storage = LocalStorage()

    async def create_document(
        self,
        tenant_id: UUID,
        knowledge_base_id: UUID,
        uploaded_by: UUID,
        filename: str,
        storage_key: str,
        content_type: str,
        file_size: int,
    ) -> Document:
        knowledge_base = await self.knowledge_base_repository.get_by_id(
            knowledge_base_id=knowledge_base_id,
            tenant_id=tenant_id,
        )

        if knowledge_base is None:
            raise ValueError("Knowledge base not found")

        document = Document(
            id=uuid4(),
            tenant_id=tenant_id,
            knowledge_base_id=knowledge_base_id,
            uploaded_by=uploaded_by,
            filename=filename,
            storage_key=storage_key,
            content_type=content_type,
            file_size=file_size,
        )

        try:
            document = await self.repository.create(document)
            await self.session.commit()
            return document
        except IntegrityError:
            await self.session.rollback()
            raise

    async def get_document(
        self,
        tenant_id: UUID,
        document_id: UUID,
    ) -> Document | None:
        return await self.repository.get_by_id(
            document_id=document_id,
            tenant_id=tenant_id,
        )

    async def get_documents_by_knowledge_base(
        self,
        tenant_id: UUID,
        knowledge_base_id: UUID,
    ) -> list[Document]:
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

    async def get_documents_by_tenant(
        self,
        tenant_id: UUID,
    ) -> list[Document]:
        return await self.repository.get_by_tenant(
            tenant_id=tenant_id,
        )

    async def upload_document(
        self,
        tenant_id: UUID,
        knowledge_base_id: UUID,
        uploaded_by: UUID,
        filename: str,
        content_type: str,
        file_content: bytes,
    ) -> Document:
        knowledge_base = await self.knowledge_base_repository.get_by_id(
            knowledge_base_id=knowledge_base_id,
            tenant_id=tenant_id,
        )

        if knowledge_base is None:
            raise ValueError("Knowledge base not found")

        document_id = uuid4()
        file_size = len(file_content)

        storage_key = await self.storage.save(
            file_content=file_content,
            tenant_id=tenant_id,
            knowledge_base_id=knowledge_base_id,
            document_id=document_id,
            extension=".pdf",
        )

        document = Document(
            id=document_id,
            tenant_id=tenant_id,
            knowledge_base_id=knowledge_base_id,
            uploaded_by=uploaded_by,
            filename=filename,
            storage_key=storage_key,
            content_type=content_type,
            file_size=file_size,
        )

        try:
            document = await self.repository.create(document)
            await self.session.commit()
            return document
        except IntegrityError:
            await self.session.rollback()
            await self.storage.delete(storage_key)
            raise

    async def extract_document_text(
        self,
        tenant_id: UUID,
        document_id: UUID,
    ) -> str:
        document = await self.repository.get_by_id(
            document_id=document_id,
            tenant_id=tenant_id,
        )

        if document is None:
            raise ValueError("Document not found")

        file_path = await self.storage.get_path(document.storage_key)

        text = await self.pdf_extractor.extract_text(file_path)

        if not text.strip():
            raise ValueError("No text could be extracted from the document")

        return text

    async def update_status(
        self,
        document_id: UUID,
        status: str,
        error_message: str | None = None,
    ) -> Document | None:
        document = await self.repository.update_status(
            document_id=document_id,
            status=status,
            error_message=error_message,
        )

        if document is None:
            return None

        await self.session.commit()

        return document