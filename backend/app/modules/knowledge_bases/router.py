from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import (
    require_tenant_admin,
    require_tenant_member,
    require_tenant_owner,
)
from app.infrastructure.database.session import get_db_session
from app.modules.knowledge_bases.repository import KnowledgeBaseRepository
from app.modules.knowledge_bases.schemas import (
    KnowledgeBaseCreate,
    KnowledgeBaseResponse,
    KnowledgeBaseUpdate,
)
from app.modules.knowledge_bases.service import KnowledgeBaseService
from app.modules.memberships.models import Membership

router = APIRouter(
    prefix="/knowledge-bases",
    tags=["knowledge-bases"],
)


@router.post(
    "",
    response_model=KnowledgeBaseResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_knowledge_base(
    tenant_id: UUID,
    data: KnowledgeBaseCreate,
    membership: Membership = Depends(require_tenant_admin),
    session: AsyncSession = Depends(get_db_session),
) -> KnowledgeBaseResponse:

    repository = KnowledgeBaseRepository(session)
    service = KnowledgeBaseService(repository)

    try:
        knowledge_base = await service.create_knowledge_base(
            tenant_id=tenant_id,
            name=data.name,
            description=data.description,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return KnowledgeBaseResponse.model_validate(
        knowledge_base
    )


@router.get(
    "",
    response_model=list[KnowledgeBaseResponse],
)
async def get_knowledge_bases(
    tenant_id: UUID,
    membership: Membership = Depends(require_tenant_member),
    session: AsyncSession = Depends(get_db_session),
) -> list[KnowledgeBaseResponse]:

    repository = KnowledgeBaseRepository(session)
    service = KnowledgeBaseService(repository)

    knowledge_bases = await service.get_knowledge_bases(
        tenant_id=tenant_id,
    )

    return [
        KnowledgeBaseResponse.model_validate(
            knowledge_base
        )
        for knowledge_base in knowledge_bases
    ]


@router.get(
    "/{knowledge_base_id}",
    response_model=KnowledgeBaseResponse,
)
async def get_knowledge_base(
    knowledge_base_id: UUID,
    tenant_id: UUID,
    membership: Membership = Depends(require_tenant_member),
    session: AsyncSession = Depends(get_db_session),
) -> KnowledgeBaseResponse:

    repository = KnowledgeBaseRepository(session)
    service = KnowledgeBaseService(repository)

    knowledge_base = await service.get_knowledge_base(
        tenant_id=tenant_id,
        knowledge_base_id=knowledge_base_id,
    )

    if knowledge_base is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Knowledge base not found",
        )

    return KnowledgeBaseResponse.model_validate(
        knowledge_base
    )


@router.patch(
    "/{knowledge_base_id}",
    response_model=KnowledgeBaseResponse,
)
async def update_knowledge_base(
    knowledge_base_id: UUID,
    tenant_id: UUID,
    data: KnowledgeBaseUpdate,
    membership: Membership = Depends(require_tenant_admin),
    session: AsyncSession = Depends(get_db_session),
) -> KnowledgeBaseResponse:

    repository = KnowledgeBaseRepository(session)
    service = KnowledgeBaseService(repository)

    try:
        knowledge_base = await service.update_knowledge_base(
            tenant_id=tenant_id,
            knowledge_base_id=knowledge_base_id,
            name=data.name,
            description=data.description,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    if knowledge_base is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Knowledge base not found",
        )

    return KnowledgeBaseResponse.model_validate(
        knowledge_base
    )


@router.delete(
    "/{knowledge_base_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_knowledge_base(
    knowledge_base_id: UUID,
    tenant_id: UUID,
    membership: Membership = Depends(require_tenant_owner),
    session: AsyncSession = Depends(get_db_session),
) -> None:

    repository = KnowledgeBaseRepository(session)
    service = KnowledgeBaseService(repository)

    knowledge_base = await service.delete_knowledge_base(
        tenant_id=tenant_id,
        knowledge_base_id=knowledge_base_id,
    )

    if knowledge_base is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Knowledge base not found",
        )