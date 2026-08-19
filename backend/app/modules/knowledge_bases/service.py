from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError

from app.modules.knowledge_bases.models import KnowledgeBase
from app.modules.knowledge_bases.repository import KnowledgeBaseRepository


class KnowledgeBaseService:
    def __init__(
        self,
        repository: KnowledgeBaseRepository,
    ):
        self.repository = repository

    async def create_knowledge_base(
        self,
        tenant_id: UUID,
        name: str,
        description: str | None = None,
    ) -> KnowledgeBase:

        existing_knowledge_base = (
            await self.repository.get_by_tenant_and_name(
                tenant_id=tenant_id,
                name=name,
            )
        )

        if existing_knowledge_base is not None:
            raise ValueError(
                "Knowledge base with this name already exists"
            )

        knowledge_base = KnowledgeBase(
            id=uuid4(),
            tenant_id=tenant_id,
            name=name,
            description=description,
        )

        try:
            knowledge_base = await self.repository.create(
                knowledge_base
            )

            await self.repository.session.commit()

            return knowledge_base

        except IntegrityError as exc:
            await self.repository.session.rollback()

            raise ValueError(
                "Knowledge base with this name already exists"
            ) from exc

    async def get_knowledge_base(
        self,
        tenant_id: UUID,
        knowledge_base_id: UUID,
    ) -> KnowledgeBase | None:

        return await self.repository.get_by_id(
            knowledge_base_id=knowledge_base_id,
            tenant_id=tenant_id,
        )

    async def get_knowledge_base_by_tenant_and_name(
        self,
        tenant_id: UUID,
        name: str,
    ) -> KnowledgeBase | None:

        return await self.repository.get_by_tenant_and_name(
            tenant_id=tenant_id,
            name=name,
        )

    async def get_knowledge_bases(
        self,
        tenant_id: UUID,
    ) -> list[KnowledgeBase]:

        return await self.repository.get_all_by_tenant(
            tenant_id=tenant_id,
        )

    async def update_knowledge_base(
        self,
        tenant_id: UUID,
        knowledge_base_id: UUID,
        name: str | None = None,
        description: str | None = None,
    ) -> KnowledgeBase | None:

        knowledge_base = await self.repository.get_by_id(
            tenant_id=tenant_id,
            knowledge_base_id=knowledge_base_id,
        )

        if knowledge_base is None:
            return None

        if name is not None and name != knowledge_base.name:
            existing_knowledge_base = (
                await self.repository.get_by_tenant_and_name(
                    tenant_id=tenant_id,
                    name=name,
                )
            )

            if existing_knowledge_base is not None:
                raise ValueError(
                    "Knowledge base with this name already exists"
                )

        try:
            knowledge_base = await self.repository.update(
                knowledge_base=knowledge_base,
                name=name,
                description=description,
            )

            await self.repository.session.commit()

            return knowledge_base

        except IntegrityError as exc:
            await self.repository.session.rollback()

            raise ValueError(
                "Knowledge base with this name already exists"
            ) from exc

    async def delete_knowledge_base(
        self,
        tenant_id: UUID,
        knowledge_base_id: UUID,
    ) -> KnowledgeBase | None:

        knowledge_base = await self.repository.get_by_id(
            tenant_id=tenant_id,
            knowledge_base_id=knowledge_base_id,
        )

        if knowledge_base is None:
            return None

        await self.repository.delete(knowledge_base)

        await self.repository.session.commit()

        return knowledge_base
    