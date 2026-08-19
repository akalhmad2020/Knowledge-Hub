from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.chat.models import (
    ChatMessage,
    ChatMessageRole,
    Conversation,
)


class ConversationRepository:
    def __init__(
        self,
        session: AsyncSession,
    ) -> None:
        self.session = session

    async def create(
        self,
        conversation: Conversation,
    ) -> Conversation:
        self.session.add(conversation)

        await self.session.flush()

        return conversation

    async def get_by_id(
        self,
        *,
        conversation_id: UUID,
        tenant_id: UUID,
        user_id: UUID,
    ) -> Conversation | None:
        result = await self.session.execute(
            select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.tenant_id == tenant_id,
                Conversation.user_id == user_id,
                Conversation.deleted_at.is_(None),
            )
        )

        return result.scalar_one_or_none()

    async def get_all_by_user(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
    ) -> list[Conversation]:
        result = await self.session.execute(
            select(Conversation)
            .where(
                Conversation.tenant_id == tenant_id,
                Conversation.user_id == user_id,
                Conversation.deleted_at.is_(None),
            )
            .order_by(
                Conversation.updated_at.desc(),
                Conversation.id.desc(),
            )
        )

        return list(result.scalars().all())

    async def update_title(
        self,
        conversation: Conversation,
        title: str,
    ) -> Conversation:
        conversation.title = title

        await self.session.flush()

        return conversation

    async def delete(
        self,
        conversation: Conversation,
    ) -> None:
        conversation.deleted_at = datetime.now(UTC)

        await self.session.flush()


class ChatMessageRepository:
    def __init__(
        self,
        session: AsyncSession,
    ) -> None:
        self.session = session

    async def create(
        self,
        message: ChatMessage,
    ) -> ChatMessage:
        self.session.add(message)

        await self.session.flush()

        return message

    async def get_by_id(
        self,
        *,
        message_id: UUID,
        conversation_id: UUID,
    ) -> ChatMessage | None:
        result = await self.session.execute(
            select(ChatMessage).where(
                ChatMessage.id == message_id,
                ChatMessage.conversation_id == conversation_id,
            )
        )

        return result.scalar_one_or_none()

    async def get_all_by_conversation(
        self,
        *,
        conversation_id: UUID,
    ) -> list[ChatMessage]:
        result = await self.session.execute(
            select(ChatMessage)
            .where(
                ChatMessage.conversation_id == conversation_id,
            )
            .order_by(
                ChatMessage.created_at.asc(),
                ChatMessage.id.asc(),
            )
        )

        return list(result.scalars().all())

    async def get_recent(
        self,
        *,
        conversation_id: UUID,
        limit: int = 20,
    ) -> list[ChatMessage]:
        if limit <= 0:
            return []

        result = await self.session.execute(
            select(ChatMessage)
            .where(
                ChatMessage.conversation_id == conversation_id,
            )
            .order_by(
                ChatMessage.created_at.desc(),
                ChatMessage.id.desc(),
            )
            .limit(limit)
        )

        messages = list(result.scalars().all())
        messages.reverse()

        return messages

    async def count_by_conversation(
        self,
        *,
        conversation_id: UUID,
    ) -> int:
        result = await self.session.execute(
            select(
                func.count(ChatMessage.id)
            ).where(
                ChatMessage.conversation_id == conversation_id,
            )
        )

        return int(result.scalar_one())

    @staticmethod
    def is_user_message(
        message: ChatMessage,
    ) -> bool:
        return message.role == ChatMessageRole.USER