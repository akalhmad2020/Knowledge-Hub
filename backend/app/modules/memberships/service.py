
from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.memberships.models import (
    Membership,
    MembershipRole,
)
from app.modules.memberships.repository import MembershipRepository
from app.modules.tenants.models import Tenant
from app.modules.users.models import User


class MembershipService:
    def __init__(
        self,
        session: AsyncSession,
    ):
        self.session = session
        self.repository = MembershipRepository(session)

    async def get_membership(
        self,
        tenant_id: UUID,
        user_id: UUID,
    ) -> Membership | None:
        return await self.repository.get_by_tenant_and_user(
            tenant_id=tenant_id,
            user_id=user_id,
        )

    async def get_membership_by_id(
        self,
        membership_id: UUID,
    ) -> Membership | None:
        return await self.repository.get_by_id(
            membership_id=membership_id,
        )

    async def get_membership_by_id_and_tenant(
        self,
        membership_id: UUID,
        tenant_id: UUID,
    ) -> Membership | None:
        return await self.repository.get_by_id_and_tenant(
            membership_id=membership_id,
            tenant_id=tenant_id,
        )

    async def get_memberships_by_tenant(
        self,
        tenant_id: UUID,
    ) -> list[Membership]:
        return await self.repository.get_by_tenant(
            tenant_id=tenant_id,
        )

    async def get_memberships_by_user(
        self,
        user_id: UUID,
    ) -> list[Membership]:
        return await self.repository.get_by_user(
            user_id=user_id,
        )

    async def create_membership(
        self,
        tenant_id: UUID,
        user_id: UUID,
        role: MembershipRole = MembershipRole.MEMBER,
        *,
        commit: bool = True,
    ) -> Membership:
        tenant = await self.session.get(
            Tenant,
            tenant_id,
        )

        if tenant is None:
            raise LookupError("Tenant not found")

        if tenant.deleted_at is not None:
            raise LookupError("Tenant not found")

        user = await self.session.get(
            User,
            user_id,
        )

        if user is None:
            raise LookupError("User not found")

        if user.deleted_at is not None:
            raise LookupError("User not found")

        existing_membership = (
            await self.repository.get_by_tenant_and_user(
                tenant_id=tenant_id,
                user_id=user_id,
            )
        )

        if existing_membership is not None:
            raise ValueError(
                "User is already a member of this tenant"
            )

        membership = Membership(
            id=uuid4(),
            tenant_id=tenant_id,
            user_id=user_id,
            role=role,
        )

        try:
            membership = await self.repository.create(
                membership,
            )

            if commit:
                await self.session.commit()

            return membership

        except IntegrityError as exc:
            await self.session.rollback()

            if "uq_memberships_active_tenant_user" in str(
                exc.orig
            ):
                raise ValueError(
                    "User is already a member of this tenant"
                ) from exc

            raise

    async def update_membership(
        self,
        membership_id: UUID,
        role: MembershipRole,
    ) -> Membership | None:
        membership = await self.repository.get_by_id(
            membership_id=membership_id,
        )

        if membership is None:
            return None

        membership.role = role

        await self.session.flush()
        await self.session.commit()
        await self.session.refresh(membership)

        return membership

    async def delete_membership(
        self,
        membership_id: UUID,
    ) -> Membership | None:
        membership = await self.repository.get_by_id(
            membership_id=membership_id,
        )

        if membership is None:
            return None

        await self.repository.delete(membership)

        await self.session.commit()

        return membership

