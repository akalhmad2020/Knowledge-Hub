from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import (
    get_current_user,
    require_tenant_admin,
    require_tenant_member,
    require_tenant_owner,
)
from app.infrastructure.database.session import get_db_session
from app.modules.memberships.models import Membership, MembershipRole
from app.modules.memberships.schemas import (
    MembershipCreate,
    MembershipResponse,
    MembershipUpdate,
)
from app.modules.memberships.service import MembershipService
from app.modules.users.models import User

router = APIRouter(
    prefix="/memberships",
    tags=["memberships"],
)


@router.post(
    "",
    response_model=MembershipResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_membership(
    data: MembershipCreate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> MembershipResponse:
    """
    Create a membership for a user.

    Only OWNER or ADMIN of the target tenant
    can create a membership.
    """

    service = MembershipService(session)

    current_membership = await service.get_membership(
        tenant_id=data.tenant_id,
        user_id=current_user.id,
    )

    if current_membership is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is not a member of this tenant",
        )

    if current_membership.role not in {
        MembershipRole.OWNER,
        MembershipRole.ADMIN,
    }:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin permission required",
        )

    try:
        membership = await service.create_membership(
            tenant_id=data.tenant_id,
            user_id=data.user_id,
            role=data.role,
        )

    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return MembershipResponse.model_validate(membership)


@router.get(
    "/me",
    response_model=list[MembershipResponse],
)
async def get_my_memberships(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> list[MembershipResponse]:
    """
    Get all active tenant memberships for the current user.
    """

    service = MembershipService(session)

    memberships = await service.get_memberships_by_user(
        user_id=current_user.id,
    )

    return [
        MembershipResponse.model_validate(membership)
        for membership in memberships
    ]


@router.get(
    "",
    response_model=list[MembershipResponse],
)
async def get_memberships(
    tenant_id: UUID,
    current_membership: Membership = Depends(
        require_tenant_admin,
    ),
    session: AsyncSession = Depends(get_db_session),
) -> list[MembershipResponse]:

    if current_membership.tenant_id != tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot access memberships of another tenant",
        )

    service = MembershipService(session)

    memberships = await service.get_memberships_by_tenant(
        tenant_id=tenant_id,
    )

    return [
        MembershipResponse.model_validate(membership)
        for membership in memberships
    ]


@router.get(
    "/{membership_id}",
    response_model=MembershipResponse,
)
async def get_membership(
    membership_id: UUID,
    tenant_id: UUID,
    current_membership: Membership = Depends(
        require_tenant_member,
    ),
    session: AsyncSession = Depends(get_db_session),
) -> MembershipResponse:

    if current_membership.tenant_id != tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot access membership from another tenant",
        )

    service = MembershipService(session)

    membership = await service.get_membership_by_id_and_tenant(
        membership_id=membership_id,
        tenant_id=tenant_id,
    )

    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Membership not found",
        )

    return MembershipResponse.model_validate(membership)


@router.patch(
    "/{membership_id}",
    response_model=MembershipResponse,
)
async def update_membership(
    membership_id: UUID,
    tenant_id: UUID,
    data: MembershipUpdate,
    current_membership: Membership = Depends(
        require_tenant_admin,
    ),
    session: AsyncSession = Depends(get_db_session),
) -> MembershipResponse:

    if current_membership.tenant_id != tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot manage memberships of another tenant",
        )

    service = MembershipService(session)

    membership = await service.get_membership_by_id_and_tenant(
        membership_id=membership_id,
        tenant_id=tenant_id,
    )

    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Membership not found",
        )

    updated = await service.update_membership(
        membership_id=membership_id,
        role=data.role,
    )

    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Membership not found",
        )

    return MembershipResponse.model_validate(updated)


@router.delete(
    "/{membership_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_membership(
    membership_id: UUID,
    tenant_id: UUID,
    current_membership: Membership = Depends(
        require_tenant_owner,
    ),
    session: AsyncSession = Depends(get_db_session),
) -> None:

    if current_membership.tenant_id != tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot manage memberships of another tenant",
        )

    service = MembershipService(session)

    membership = await service.get_membership_by_id_and_tenant(
        membership_id=membership_id,
        tenant_id=tenant_id,
    )

    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Membership not found",
        )

    deleted = await service.delete_membership(
        membership_id=membership_id,
    )

    if deleted is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Membership not found",
        )
        