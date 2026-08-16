from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.session import get_db_session
from app.modules.memberships.models import MembershipRole
from app.modules.memberships.schemas import (
    MembershipCreate,
    MembershipResponse,
    MembershipUpdate,
)
from app.modules.memberships.service import MembershipService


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
    session: AsyncSession = Depends(get_db_session),
) -> MembershipResponse:

    service = MembershipService(session)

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

    return MembershipResponse.model_validate(
        membership
    )


@router.get(
    "",
    response_model=list[MembershipResponse],
)
async def get_memberships(
    tenant_id: UUID,
    session: AsyncSession = Depends(get_db_session),
) -> list[MembershipResponse]:

    service = MembershipService(session)

    memberships = (
        await service.get_memberships_by_tenant(
            tenant_id=tenant_id,
        )
    )

    return [
        MembershipResponse.model_validate(
            membership
        )
        for membership in memberships
    ]


@router.get(
    "/{membership_id}",
    response_model=MembershipResponse,
)
async def get_membership(
    membership_id: UUID,
    session: AsyncSession = Depends(get_db_session),
) -> MembershipResponse:

    service = MembershipService(session)

    membership = await service.get_membership_by_id(
        membership_id=membership_id,
    )

    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Membership not found",
        )

    return MembershipResponse.model_validate(
        membership
    )


@router.patch(
    "/{membership_id}",
    response_model=MembershipResponse,
)
async def update_membership(
    membership_id: UUID,
    data: MembershipUpdate,
    session: AsyncSession = Depends(get_db_session),
) -> MembershipResponse:

    service = MembershipService(session)

    membership = await service.update_membership(
        membership_id=membership_id,
        role=data.role,
    )

    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Membership not found",
        )

    return MembershipResponse.model_validate(
        membership
    )


@router.delete(
    "/{membership_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_membership(
    membership_id: UUID,
    session: AsyncSession = Depends(get_db_session),
) -> None:

    service = MembershipService(session)

    membership = await service.delete_membership(
        membership_id=membership_id,
    )

    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Membership not found",
        )