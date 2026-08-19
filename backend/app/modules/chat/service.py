import logging
from time import perf_counter
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.chat.models import (
    ChatMessage,
    ChatMessageRole,
    Conversation,
)
from app.modules.chat.repository import (
    ChatMessageRepository,
    ConversationRepository,
)
from app.modules.chat.schemas import (
    ChatAnswerResponse,
    ChatMessageResponse,
    ConversationDetailResponse,
    ConversationResponse,
)
from app.modules.rag.service import RAGService


logger = logging.getLogger(__name__)


class ChatService:
    def __init__(
        self,
        session: AsyncSession,
        *,
        rag_service: RAGService | None = None,
    ) -> None:
        self.session = session

        self.conversation_repository = ConversationRepository(
            session
        )

        self.message_repository = ChatMessageRepository(
            session
        )

        self.rag_service = rag_service or RAGService()

    # =========================================================
    # CONVERSATIONS
    # =========================================================

    async def create_conversation(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        knowledge_base_id: UUID,
        title: str,
    ) -> Conversation:
        title = title.strip()

        if not title:
            raise ValueError(
                "Conversation title cannot be empty"
            )

        conversation = Conversation(
            tenant_id=tenant_id,
            knowledge_base_id=knowledge_base_id,
            user_id=user_id,
            title=title,
        )

        return await self.conversation_repository.create(
            conversation
        )

    async def get_conversation(
        self,
        *,
        conversation_id: UUID,
        tenant_id: UUID,
        user_id: UUID,
    ) -> Conversation | None:
        return await self.conversation_repository.get_by_id(
            conversation_id=conversation_id,
            tenant_id=tenant_id,
            user_id=user_id,
        )

    async def list_conversations(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
    ) -> list[Conversation]:
        return await self.conversation_repository.get_all_by_user(
            tenant_id=tenant_id,
            user_id=user_id,
        )

    async def update_conversation_title(
        self,
        *,
        conversation_id: UUID,
        tenant_id: UUID,
        user_id: UUID,
        title: str,
    ) -> Conversation:
        conversation = await self.get_conversation(
            conversation_id=conversation_id,
            tenant_id=tenant_id,
            user_id=user_id,
        )

        if conversation is None:
            raise ValueError(
                "Conversation not found"
            )

        title = title.strip()

        if not title:
            raise ValueError(
                "Conversation title cannot be empty"
            )

        return await self.conversation_repository.update_title(
            conversation,
            title,
        )

    async def delete_conversation(
        self,
        *,
        conversation_id: UUID,
        tenant_id: UUID,
        user_id: UUID,
    ) -> None:
        conversation = await self.get_conversation(
            conversation_id=conversation_id,
            tenant_id=tenant_id,
            user_id=user_id,
        )

        if conversation is None:
            raise ValueError(
                "Conversation not found"
            )

        await self.conversation_repository.delete(
            conversation
        )

    # =========================================================
    # MESSAGES
    # =========================================================

    async def get_messages(
        self,
        *,
        conversation_id: UUID,
        tenant_id: UUID,
        user_id: UUID,
    ) -> list[ChatMessage]:
        conversation = await self.get_conversation(
            conversation_id=conversation_id,
            tenant_id=tenant_id,
            user_id=user_id,
        )

        if conversation is None:
            raise ValueError(
                "Conversation not found"
            )

        return await self.message_repository.get_all_by_conversation(
            conversation_id=conversation_id,
        )

    # =========================================================
    # SEND MESSAGE
    # =========================================================

    async def send_message(
        self,
        *,
        conversation_id: UUID,
        tenant_id: UUID,
        user_id: UUID,
        content: str,
        retrieval_k: int = 20,
        final_k: int = 5,
    ) -> ChatAnswerResponse:
        """
        Send a message through the complete RAG pipeline.

        Timing instrumentation only.
        Business behavior and response schema remain unchanged.
        """

        total_start = perf_counter()

        # =========================================================
        # 1. Validate content
        # =========================================================

        validation_start = perf_counter()

        content = content.strip()

        if not content:
            raise ValueError(
                "Message cannot be empty"
            )

        validation_time = perf_counter() - validation_start

        # =========================================================
        # 2. Load conversation
        # =========================================================

        conversation_start = perf_counter()

        conversation = await self.get_conversation(
            conversation_id=conversation_id,
            tenant_id=tenant_id,
            user_id=user_id,
        )

        conversation_time = perf_counter() - conversation_start

        if conversation is None:
            raise ValueError(
                "Conversation not found"
            )

        # =========================================================
        # 3. Persist user message
        # =========================================================

        user_persistence_start = perf_counter()

        user_message = ChatMessage(
            conversation_id=conversation.id,
            role=ChatMessageRole.USER,
            content=content,
        )

        user_message = (
            await self.message_repository.create(
                user_message
            )
        )

        user_persistence_time = (
            perf_counter()
            - user_persistence_start
        )

        # =========================================================
        # 4. RAG
        # =========================================================

        rag_start = perf_counter()

        rag_result = await self.rag_service.answer(
            question=content,
            tenant_id=tenant_id,
            knowledge_base_id=conversation.knowledge_base_id,
            retrieval_k=retrieval_k,
            final_k=final_k,
        )

        rag_time = perf_counter() - rag_start

        # =========================================================
        # 5. Persist assistant message
        # =========================================================

        assistant_persistence_start = perf_counter()

        assistant_message = ChatMessage(
            conversation_id=conversation.id,
            role=ChatMessageRole.ASSISTANT,
            content=rag_result.answer,
        )

        assistant_message = (
            await self.message_repository.create(
                assistant_message
            )
        )

        conversation.updated_at = (
            assistant_message.created_at
        )

        await self.session.flush()

        assistant_persistence_time = (
            perf_counter()
            - assistant_persistence_start
        )

        # =========================================================
        # 6. Build response
        # =========================================================

        response_start = perf_counter()

        response = ChatAnswerResponse(
            conversation_id=conversation.id,
            user_message=ChatMessageResponse.model_validate(
                user_message
            ),
            assistant_message=ChatMessageResponse.model_validate(
                assistant_message
            ),
            confidence=rag_result.confidence,
            chunks=[
                {
                    "document_id": chunk.document_id,
                    "chunk_index": chunk.chunk_index,
                    "text": chunk.text,
                    "retrieval_score": chunk.retrieval_score,
                    "reranker_score": chunk.reranker_score,
                }
                for chunk in rag_result.chunks
            ],
        )

        response_time = perf_counter() - response_start

        # =========================================================
        # 7. Total
        # =========================================================

        total_time = perf_counter() - total_start

        logger.info(
            "CHAT timing | "
            "validation=%.3fs "
            "conversation=%.3fs "
            "user_persistence=%.3fs "
            "rag=%.3fs "
            "assistant_persistence=%.3fs "
            "response=%.3fs "
            "total=%.3fs "
            "model=%s",
            validation_time,
            conversation_time,
            user_persistence_time,
            rag_time,
            assistant_persistence_time,
            response_time,
            total_time,
            self.rag_service.model,
        )

        return response

    # =========================================================
    # DETAIL
    # =========================================================

    async def get_conversation_detail(
        self,
        *,
        conversation_id: UUID,
        tenant_id: UUID,
        user_id: UUID,
    ) -> ConversationDetailResponse:
        conversation = await self.get_conversation(
            conversation_id=conversation_id,
            tenant_id=tenant_id,
            user_id=user_id,
        )

        if conversation is None:
            raise ValueError(
                "Conversation not found"
            )

        messages = (
            await self.message_repository.get_all_by_conversation(
                conversation_id=conversation.id,
            )
        )

        return ConversationDetailResponse(
            conversation=ConversationResponse.model_validate(
                conversation
            ),
            messages=[
                ChatMessageResponse.model_validate(
                    message
                )
                for message in messages
            ],
        )