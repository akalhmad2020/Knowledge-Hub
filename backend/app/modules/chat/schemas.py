from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.modules.chat.models import ChatMessageRole
from app.modules.rag.schemas import (
    RAGChunkResponse,
    RAGConfidenceResponse,
)


class ConversationCreate(BaseModel):
    knowledge_base_id: UUID

    title: str = Field(
        default="New conversation",
        min_length=1,
        max_length=255,
    )


class ConversationUpdate(BaseModel):
    title: str = Field(
        min_length=1,
        max_length=255,
    )


class ConversationResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
    )

    id: UUID
    tenant_id: UUID
    knowledge_base_id: UUID
    user_id: UUID
    title: str
    created_at: datetime
    updated_at: datetime


class ChatMessageCreate(BaseModel):
    content: str = Field(
        min_length=1,
        max_length=10000,
    )


class ChatMessageResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
    )

    id: UUID
    conversation_id: UUID
    role: ChatMessageRole
    content: str
    created_at: datetime


class ChatAnswerResponse(BaseModel):
    conversation_id: UUID

    user_message: ChatMessageResponse

    assistant_message: ChatMessageResponse

    confidence: RAGConfidenceResponse

    chunks: list[RAGChunkResponse]


class ConversationDetailResponse(BaseModel):
    conversation: ConversationResponse
    messages: list[ChatMessageResponse]


class ConversationListResponse(BaseModel):
    conversations: list[ConversationResponse]