
import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import (
    get_current_user,
    require_tenant_member,
)
from app.infrastructure.database.session import get_db_session
from app.modules.chat.schemas import (
    ChatAnswerResponse,
    ChatMessageCreate,
    ChatMessageResponse,
    ConversationCreate,
    ConversationDetailResponse,
    ConversationListResponse,
    ConversationResponse,
    ConversationUpdate,
)
from app.modules.chat.service import ChatService
from app.modules.memberships.models import Membership
from app.modules.users.models import User


logger = logging.getLogger(__name__)


router = APIRouter(
    prefix="/chat",
    tags=["chat"],
)


# =========================================================
# CREATE CONVERSATION
# =========================================================


@router.post(
    "/conversations",
    response_model=ConversationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_conversation(
    data: ConversationCreate,
    tenant_id: UUID = Query(...),
    current_user: User = Depends(get_current_user),
    membership: Membership = Depends(require_tenant_member),
    session: AsyncSession = Depends(get_db_session),
) -> ConversationResponse:
    del membership

    service = ChatService(session)

    try:
        conversation = await service.create_conversation(
            tenant_id=tenant_id,
            user_id=current_user.id,
            knowledge_base_id=data.knowledge_base_id,
            title=data.title,
        )

        await session.commit()

    except ValueError as exc:
        await session.rollback()

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return ConversationResponse.model_validate(conversation)


# =========================================================
# LIST CONVERSATIONS
# =========================================================


@router.get(
    "/conversations",
    response_model=ConversationListResponse,
)
async def list_conversations(
    tenant_id: UUID = Query(...),
    current_user: User = Depends(get_current_user),
    membership: Membership = Depends(require_tenant_member),
    session: AsyncSession = Depends(get_db_session),
) -> ConversationListResponse:
    del membership

    service = ChatService(session)

    conversations = await service.list_conversations(
        tenant_id=tenant_id,
        user_id=current_user.id,
    )

    return ConversationListResponse(
        conversations=[
            ConversationResponse.model_validate(conversation)
            for conversation in conversations
        ]
    )


# =========================================================
# GET CONVERSATION
# =========================================================


@router.get(
    "/conversations/{conversation_id}",
    response_model=ConversationDetailResponse,
)
async def get_conversation(
    conversation_id: UUID,
    tenant_id: UUID = Query(...),
    current_user: User = Depends(get_current_user),
    membership: Membership = Depends(require_tenant_member),
    session: AsyncSession = Depends(get_db_session),
) -> ConversationDetailResponse:
    del membership

    service = ChatService(session)

    try:
        return await service.get_conversation_detail(
            conversation_id=conversation_id,
            tenant_id=tenant_id,
            user_id=current_user.id,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


# =========================================================
# UPDATE CONVERSATION TITLE
# =========================================================


@router.patch(
    "/conversations/{conversation_id}",
    response_model=ConversationResponse,
)
async def update_conversation(
    conversation_id: UUID,
    data: ConversationUpdate,
    tenant_id: UUID = Query(...),
    current_user: User = Depends(get_current_user),
    membership: Membership = Depends(require_tenant_member),
    session: AsyncSession = Depends(get_db_session),
) -> ConversationResponse:
    del membership

    service = ChatService(session)

    try:
        conversation = await service.update_conversation_title(
            conversation_id=conversation_id,
            tenant_id=tenant_id,
            user_id=current_user.id,
            title=data.title,
        )

        await session.commit()

    except ValueError as exc:
        await session.rollback()

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return ConversationResponse.model_validate(conversation)


# =========================================================
# DELETE CONVERSATION
# =========================================================


@router.delete(
    "/conversations/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_conversation(
    conversation_id: UUID,
    tenant_id: UUID = Query(...),
    current_user: User = Depends(get_current_user),
    membership: Membership = Depends(require_tenant_member),
    session: AsyncSession = Depends(get_db_session),
) -> None:
    del membership

    service = ChatService(session)

    try:
        await service.delete_conversation(
            conversation_id=conversation_id,
            tenant_id=tenant_id,
            user_id=current_user.id,
        )

        await session.commit()

    except ValueError as exc:
        await session.rollback()

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


# =========================================================
# GET MESSAGES
# =========================================================


@router.get(
    "/conversations/{conversation_id}/messages",
    response_model=list[ChatMessageResponse],
)
async def get_messages(
    conversation_id: UUID,
    tenant_id: UUID = Query(...),
    current_user: User = Depends(get_current_user),
    membership: Membership = Depends(require_tenant_member),
    session: AsyncSession = Depends(get_db_session),
) -> list[ChatMessageResponse]:
    del membership

    service = ChatService(session)

    try:
        messages = await service.get_messages(
            conversation_id=conversation_id,
            tenant_id=tenant_id,
            user_id=current_user.id,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return [
        ChatMessageResponse.model_validate(message)
        for message in messages
    ]


# =========================================================
# SEND MESSAGE
# =========================================================


@router.post(
    "/conversations/{conversation_id}/messages",
    response_model=ChatAnswerResponse,
    status_code=status.HTTP_200_OK,
)
async def send_message(
    conversation_id: UUID,
    data: ChatMessageCreate,
    tenant_id: UUID = Query(...),
    current_user: User = Depends(get_current_user),
    membership: Membership = Depends(require_tenant_member),
    session: AsyncSession = Depends(get_db_session),
) -> ChatAnswerResponse:
    del membership

    service = ChatService(session)

    # Preserve the primitive UUID before any operation that may
    # commit, rollback, or expire the SQLAlchemy ORM instance.
    user_id = current_user.id

    try:
        result = await service.send_message(
            conversation_id=conversation_id,
            tenant_id=tenant_id,
            user_id=user_id,
            content=data.content.strip(),
        )

        await session.commit()

        return result

    except ValueError as exc:
        await session.rollback()

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except Exception:
        await session.rollback()

        logger.exception(
            "Failed to generate assistant response "
            "for conversation_id=%s tenant_id=%s user_id=%s",
            conversation_id,
            tenant_id,
            user_id,
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate assistant response",
        ) from None

