from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.infrastructure.database.session import AsyncSessionLocal
from app.modules.documents.models import Document, DocumentStatus
from app.modules.documents.repository import DocumentRepository
from app.modules.knowledge_bases.models import KnowledgeBase
from app.modules.tenants.models import Tenant, TenantStatus
from app.modules.users.models import User


@pytest.mark.asyncio
async def test_create_and_get_document():
    async with AsyncSessionLocal() as session:
        tenant = Tenant(
            id=uuid4(),
            name="Document Tenant",
            slug=f"document-{uuid4().hex[:8]}",
            status=TenantStatus.ACTIVE,
        )

        user = User(
            id=uuid4(),
            email=f"user-{uuid4().hex[:8]}@example.com",
            password_hash="hashed-password",
            is_active=True,
        )

        knowledge_base = KnowledgeBase(
            id=uuid4(),
            tenant=tenant,
            name="Engineering",
            description="Engineering documents",
        )

        session.add_all(
            [
                tenant,
                user,
                knowledge_base,
            ]
        )

        await session.flush()

        repository = DocumentRepository(session)

        document = Document(
            id=uuid4(),
            tenant_id=tenant.id,
            knowledge_base_id=knowledge_base.id,
            uploaded_by=user.id,
            filename="architecture.pdf",
            storage_key=f"documents/{uuid4()}",
            content_type="application/pdf",
            file_size=1024,
            status=DocumentStatus.UPLOADED,
        )

        created = await repository.create(document)

        await session.commit()

        result = await repository.get_by_id(
            document_id=created.id,
            tenant_id=tenant.id,
        )

        assert result is not None
        assert result.id == created.id
        assert result.filename == "architecture.pdf"
        assert result.tenant_id == tenant.id
        assert result.knowledge_base_id == knowledge_base.id
        assert result.uploaded_by == user.id
        assert result.status == DocumentStatus.UPLOADED


@pytest.mark.asyncio
async def test_get_by_id_ignores_soft_deleted_document():
    async with AsyncSessionLocal() as session:
        tenant = Tenant(
            id=uuid4(),
            name="Deleted Document Tenant",
            slug=f"deleted-document-{uuid4().hex[:8]}",
            status=TenantStatus.ACTIVE,
        )

        user = User(
            id=uuid4(),
            email=f"user-{uuid4().hex[:8]}@example.com",
            password_hash="hashed-password",
            is_active=True,
        )

        knowledge_base = KnowledgeBase(
            id=uuid4(),
            tenant=tenant,
            name="Deleted Documents",
        )

        session.add_all(
            [
                tenant,
                user,
                knowledge_base,
            ]
        )

        await session.flush()

        repository = DocumentRepository(session)

        document = Document(
            id=uuid4(),
            tenant_id=tenant.id,
            knowledge_base_id=knowledge_base.id,
            uploaded_by=user.id,
            filename="deleted.pdf",
            storage_key=f"documents/{uuid4()}",
            content_type="application/pdf",
            file_size=100,
            status=DocumentStatus.UPLOADED,
            deleted_at=datetime.now(UTC),
        )

        await repository.create(document)

        await session.commit()

        result = await repository.get_by_id(
            document_id=document.id,
            tenant_id=tenant.id,
        )

        assert result is None


@pytest.mark.asyncio
async def test_get_by_id_does_not_return_document_from_other_tenant():
    async with AsyncSessionLocal() as session:
        tenant_1 = Tenant(
            id=uuid4(),
            name="Tenant One",
            slug=f"tenant-one-{uuid4().hex[:8]}",
            status=TenantStatus.ACTIVE,
        )

        tenant_2 = Tenant(
            id=uuid4(),
            name="Tenant Two",
            slug=f"tenant-two-{uuid4().hex[:8]}",
            status=TenantStatus.ACTIVE,
        )

        user = User(
            id=uuid4(),
            email=f"user-{uuid4().hex[:8]}@example.com",
            password_hash="hashed-password",
            is_active=True,
        )

        knowledge_base = KnowledgeBase(
            id=uuid4(),
            tenant=tenant_1,
            name="Engineering",
        )

        session.add_all(
            [
                tenant_1,
                tenant_2,
                user,
                knowledge_base,
            ]
        )

        await session.flush()

        repository = DocumentRepository(session)

        document = Document(
            id=uuid4(),
            tenant_id=tenant_1.id,
            knowledge_base_id=knowledge_base.id,
            uploaded_by=user.id,
            filename="private.pdf",
            storage_key=f"documents/{uuid4()}",
            content_type="application/pdf",
            file_size=100,
            status=DocumentStatus.READY,
        )

        await repository.create(document)

        await session.commit()

        result = await repository.get_by_id(
            document_id=document.id,
            tenant_id=tenant_2.id,
        )

        assert result is None


@pytest.mark.asyncio
async def test_get_by_knowledge_base_returns_active_documents():
    async with AsyncSessionLocal() as session:
        tenant = Tenant(
            id=uuid4(),
            name="KB Documents Tenant",
            slug=f"kb-documents-{uuid4().hex[:8]}",
            status=TenantStatus.ACTIVE,
        )

        user = User(
            id=uuid4(),
            email=f"user-{uuid4().hex[:8]}@example.com",
            password_hash="hashed-password",
            is_active=True,
        )

        knowledge_base = KnowledgeBase(
            id=uuid4(),
            tenant=tenant,
            name="Product",
        )

        session.add_all(
            [
                tenant,
                user,
                knowledge_base,
            ]
        )

        await session.flush()

        repository = DocumentRepository(session)

        document_1 = Document(
            id=uuid4(),
            tenant_id=tenant.id,
            knowledge_base_id=knowledge_base.id,
            uploaded_by=user.id,
            filename="product.pdf",
            storage_key=f"documents/{uuid4()}",
            content_type="application/pdf",
            file_size=100,
            status=DocumentStatus.READY,
        )

        document_2 = Document(
            id=uuid4(),
            tenant_id=tenant.id,
            knowledge_base_id=knowledge_base.id,
            uploaded_by=user.id,
            filename="manual.pdf",
            storage_key=f"documents/{uuid4()}",
            content_type="application/pdf",
            file_size=200,
            status=DocumentStatus.PROCESSING,
        )

        session.add_all(
            [
                document_1,
                document_2,
            ]
        )

        await session.commit()

        results = await repository.get_by_knowledge_base(
            knowledge_base_id=knowledge_base.id,
            tenant_id=tenant.id,
        )

        assert len(results) == 2

        assert {document.id for document in results} == {
            document_1.id,
            document_2.id,
        }


@pytest.mark.asyncio
async def test_get_by_knowledge_base_ignores_soft_deleted_documents():
    async with AsyncSessionLocal() as session:
        tenant = Tenant(
            id=uuid4(),
            name="Soft Delete KB Tenant",
            slug=f"soft-delete-kb-{uuid4().hex[:8]}",
            status=TenantStatus.ACTIVE,
        )

        user = User(
            id=uuid4(),
            email=f"user-{uuid4().hex[:8]}@example.com",
            password_hash="hashed-password",
            is_active=True,
        )

        knowledge_base = KnowledgeBase(
            id=uuid4(),
            tenant=tenant,
            name="Product",
        )

        session.add_all(
            [
                tenant,
                user,
                knowledge_base,
            ]
        )

        await session.flush()

        repository = DocumentRepository(session)

        active_document = Document(
            id=uuid4(),
            tenant_id=tenant.id,
            knowledge_base_id=knowledge_base.id,
            uploaded_by=user.id,
            filename="active.pdf",
            storage_key=f"documents/{uuid4()}",
            content_type="application/pdf",
            file_size=100,
            status=DocumentStatus.READY,
        )

        deleted_document = Document(
            id=uuid4(),
            tenant_id=tenant.id,
            knowledge_base_id=knowledge_base.id,
            uploaded_by=user.id,
            filename="deleted.pdf",
            storage_key=f"documents/{uuid4()}",
            content_type="application/pdf",
            file_size=100,
            status=DocumentStatus.READY,
            deleted_at=datetime.now(UTC),
        )

        await repository.create(active_document)
        await repository.create(deleted_document)

        await session.commit()

        results = await repository.get_by_knowledge_base(
            knowledge_base_id=knowledge_base.id,
            tenant_id=tenant.id,
        )

        assert len(results) == 1
        assert results[0].id == active_document.id


@pytest.mark.asyncio
async def test_get_by_knowledge_base_does_not_return_other_tenant_data():
    async with AsyncSessionLocal() as session:
        tenant_1 = Tenant(
            id=uuid4(),
            name="Tenant One",
            slug=f"tenant-one-{uuid4().hex[:8]}",
            status=TenantStatus.ACTIVE,
        )

        tenant_2 = Tenant(
            id=uuid4(),
            name="Tenant Two",
            slug=f"tenant-two-{uuid4().hex[:8]}",
            status=TenantStatus.ACTIVE,
        )

        user = User(
            id=uuid4(),
            email=f"user-{uuid4().hex[:8]}@example.com",
            password_hash="hashed-password",
            is_active=True,
        )

        kb_1 = KnowledgeBase(
            id=uuid4(),
            tenant=tenant_1,
            name="Tenant One KB",
        )

        kb_2 = KnowledgeBase(
            id=uuid4(),
            tenant=tenant_2,
            name="Tenant Two KB",
        )

        session.add_all(
            [
                tenant_1,
                tenant_2,
                user,
                kb_1,
                kb_2,
            ]
        )

        await session.flush()

        repository = DocumentRepository(session)

        document_1 = Document(
            id=uuid4(),
            tenant_id=tenant_1.id,
            knowledge_base_id=kb_1.id,
            uploaded_by=user.id,
            filename="tenant-one.pdf",
            storage_key=f"documents/{uuid4()}",
            content_type="application/pdf",
            file_size=100,
            status=DocumentStatus.READY,
        )

        document_2 = Document(
            id=uuid4(),
            tenant_id=tenant_2.id,
            knowledge_base_id=kb_2.id,
            uploaded_by=user.id,
            filename="tenant-two.pdf",
            storage_key=f"documents/{uuid4()}",
            content_type="application/pdf",
            file_size=100,
            status=DocumentStatus.READY,
        )

        session.add_all(
            [
                document_1,
                document_2,
            ]
        )

        await session.commit()

        results = await repository.get_by_knowledge_base(
            knowledge_base_id=kb_1.id,
            tenant_id=tenant_2.id,
        )

        assert results == []


@pytest.mark.asyncio
async def test_get_by_tenant_returns_only_tenant_documents():
    async with AsyncSessionLocal() as session:
        tenant_1 = Tenant(
            id=uuid4(),
            name="Tenant One",
            slug=f"tenant-one-{uuid4().hex[:8]}",
            status=TenantStatus.ACTIVE,
        )

        tenant_2 = Tenant(
            id=uuid4(),
            name="Tenant Two",
            slug=f"tenant-two-{uuid4().hex[:8]}",
            status=TenantStatus.ACTIVE,
        )

        user = User(
            id=uuid4(),
            email=f"user-{uuid4().hex[:8]}@example.com",
            password_hash="hashed-password",
            is_active=True,
        )

        kb_1 = KnowledgeBase(
            id=uuid4(),
            tenant=tenant_1,
            name="Tenant One KB",
        )

        kb_2 = KnowledgeBase(
            id=uuid4(),
            tenant=tenant_2,
            name="Tenant Two KB",
        )

        session.add_all(
            [
                tenant_1,
                tenant_2,
                user,
                kb_1,
                kb_2,
            ]
        )

        await session.flush()

        document_1 = Document(
            id=uuid4(),
            tenant_id=tenant_1.id,
            knowledge_base_id=kb_1.id,
            uploaded_by=user.id,
            filename="tenant-one.pdf",
            storage_key=f"documents/{uuid4()}",
            content_type="application/pdf",
            file_size=100,
            status=DocumentStatus.READY,
        )

        document_2 = Document(
            id=uuid4(),
            tenant_id=tenant_2.id,
            knowledge_base_id=kb_2.id,
            uploaded_by=user.id,
            filename="tenant-two.pdf",
            storage_key=f"documents/{uuid4()}",
            content_type="application/pdf",
            file_size=100,
            status=DocumentStatus.READY,
        )

        session.add_all(
            [
                document_1,
                document_2,
            ]
        )

        await session.commit()
        repository = DocumentRepository(session)

        results = await repository.get_by_tenant(
            tenant_1.id,
        )

        assert len(results) == 1
        assert results[0].id == document_1.id


@pytest.mark.asyncio
async def test_get_by_tenant_ignores_soft_deleted_documents():
    async with AsyncSessionLocal() as session:
        tenant = Tenant(
            id=uuid4(),
            name="Soft Delete Tenant",
            slug=f"soft-delete-{uuid4().hex[:8]}",
            status=TenantStatus.ACTIVE,
        )

        user = User(
            id=uuid4(),
            email=f"user-{uuid4().hex[:8]}@example.com",
            password_hash="hashed-password",
            is_active=True,
        )

        knowledge_base = KnowledgeBase(
            id=uuid4(),
            tenant=tenant,
            name="Engineering",
        )

        session.add_all(
            [
                tenant,
                user,
                knowledge_base,
            ]
        )

        await session.flush()

        active_document = Document(
            id=uuid4(),
            tenant_id=tenant.id,
            knowledge_base_id=knowledge_base.id,
            uploaded_by=user.id,
            filename="active.pdf",
            storage_key=f"documents/{uuid4()}",
            content_type="application/pdf",
            file_size=100,
            status=DocumentStatus.READY,
        )

        deleted_document = Document(
            id=uuid4(),
            tenant_id=tenant.id,
            knowledge_base_id=knowledge_base.id,
            uploaded_by=user.id,
            filename="deleted.pdf",
            storage_key=f"documents/{uuid4()}",
            content_type="application/pdf",
            file_size=100,
            status=DocumentStatus.READY,
            deleted_at=datetime.now(UTC),
        )

        session.add_all(
            [
                active_document,
                deleted_document,
            ]
        )

        await session.commit()

        repository = DocumentRepository(session)

        results = await repository.get_by_tenant(
            tenant.id,
        )

        assert len(results) == 1
        assert results[0].id == active_document.id