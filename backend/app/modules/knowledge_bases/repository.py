from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.knowledge_bases.models import KnowledgeBase


class KnowledgeBaseRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_id(
        self,
        knowledge_base_id: UUID,
        tenant_id: UUID,
    ) -> KnowledgeBase | None:

        result = await self.session.execute(
            select(KnowledgeBase).where(
                KnowledgeBase.id == knowledge_base_id,
                KnowledgeBase.tenant_id == tenant_id,
                KnowledgeBase.deleted_at.is_(None),
            )
        )

        return result.scalar_one_or_none()

    async def get_by_tenant_and_name(
        self,
        tenant_id: UUID,
        name: str,
    ) -> KnowledgeBase | None:

        result = await self.session.execute(
            select(KnowledgeBase).where(
                KnowledgeBase.tenant_id == tenant_id,
                KnowledgeBase.name == name,
                KnowledgeBase.deleted_at.is_(None),
            )
        )

        return result.scalar_one_or_none()

    async def create(
        self,
        knowledge_base: KnowledgeBase,
    ) -> KnowledgeBase:

        self.session.add(knowledge_base)

        await self.session.flush()

        return knowledge_base

    async def get_all_by_tenant(
        self,
        tenant_id: UUID,
    ) -> list[KnowledgeBase]:

        result = await self.session.execute(
            select(KnowledgeBase)
            .where(
                KnowledgeBase.tenant_id == tenant_id,
                KnowledgeBase.deleted_at.is_(None),
            )
            .order_by(KnowledgeBase.created_at)
        )

        return list(result.scalars().all())

    async def update(
        self,
        knowledge_base: KnowledgeBase,
        name: str | None = None,
        description: str | None = None,
    ) -> KnowledgeBase:

        if name is not None:
            knowledge_base.name = name

        if description is not None:
            knowledge_base.description = description

        await self.session.flush()

        return knowledge_base

    async def delete(
        self,
        knowledge_base: KnowledgeBase,
    ) -> None:

        knowledge_base.deleted_at = datetime.now(UTC)

        await self.session.flush()
