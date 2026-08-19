from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.memberships.models import Membership


class MembershipRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_id(
        self,
        membership_id: UUID,
    ) -> Membership | None:

        result = await self.session.execute(
            select(Membership).where(
                Membership.id == membership_id,
                Membership.deleted_at.is_(None),
            )
        )

        return result.scalar_one_or_none()

    async def get_by_id_and_tenant(
        self,
        membership_id: UUID,
        tenant_id: UUID,
    ) -> Membership | None:

        result = await self.session.execute(
            select(Membership).where(
                Membership.id == membership_id,
                Membership.tenant_id == tenant_id,
                Membership.deleted_at.is_(None),
            )
        )

        return result.scalar_one_or_none()

    async def get_by_tenant_and_user(
        self,
        tenant_id: UUID,
        user_id: UUID,
    ) -> Membership | None:

        result = await self.session.execute(
            select(Membership).where(
                Membership.tenant_id == tenant_id,
                Membership.user_id == user_id,
                Membership.deleted_at.is_(None),
            )
        )

        return result.scalar_one_or_none()

    async def get_by_tenant(
        self,
        tenant_id: UUID,
    ) -> list[Membership]:

        result = await self.session.execute(
            select(Membership)
            .where(
                Membership.tenant_id == tenant_id,
                Membership.deleted_at.is_(None),
            )
            .order_by(Membership.created_at)
        )

        return list(result.scalars().all())

    async def get_by_user(
        self,
        user_id: UUID,
    ) -> list[Membership]:

        result = await self.session.execute(
            select(Membership)
            .where(
                Membership.user_id == user_id,
                Membership.deleted_at.is_(None),
            )
            .order_by(Membership.created_at)
        )

        return list(result.scalars().all())

    async def create(
        self,
        membership: Membership,
    ) -> Membership:

        self.session.add(membership)

        await self.session.flush()
        await self.session.refresh(membership)

        return membership

    async def delete(
        self,
        membership: Membership,
    ) -> None:

        membership.deleted_at = datetime.now(UTC)

        await self.session.flush()
