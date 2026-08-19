from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient

from app.api.dependencies import (
    get_current_user,
    require_tenant_member,
)
from app.infrastructure.database.session import get_db_session
from app.main import app
from app.modules.chat.schemas import (
    ChatAnswerResponse,
    ChatMessageResponse,
    ConversationDetailResponse,
    ConversationResponse,
)
from app.modules.rag.confidence import (
    ConfidenceLevel,
    ConfidenceResult,
)

TENANT_ID = UUID(
    "a750a086-4e2f-4176-8485-c56281c9a6e0"
)

KNOWLEDGE_BASE_ID = UUID(
    "91c0400a-06d5-4d40-b9b8-b825d0bfbb7b"
)

USER_ID = UUID(
    "22222222-2222-2222-2222-222222222222"
)

CONVERSATION_ID = UUID(
    "33333333-3333-3333-3333-333333333333"
)

MESSAGE_ID = UUID(
    "44444444-4444-4444-4444-444444444444"
)

ASSISTANT_MESSAGE_ID = UUID(
    "55555555-5555-5555-5555-555555555555"
)

DOCUMENT_ID = UUID(
    "11111111-1111-1111-1111-111111111111"
)

CREATED_AT = datetime(
    2026,
    8,
    18,
    9,
    0,
    tzinfo=UTC,
)

UPDATED_AT = datetime(
    2026,
    8,
    18,
    9,
    5,
    tzinfo=UTC,
)


# =========================================================
# FAKE SESSION
# =========================================================


class FakeSession:
    """
    Minimal fake AsyncSession used by router tests.

    The Chat router explicitly calls commit() and rollback().
    The previous fake_session() returned None, which caused
    AttributeError when those methods were called.
    """

    def __init__(self):
        self.commit_called = False
        self.rollback_called = False

    async def commit(self):
        self.commit_called = True

    async def rollback(self):
        self.rollback_called = True


# =========================================================
# RESPONSE FACTORIES
# =========================================================


def conversation_response(
    *,
    title: str = "Test conversation",
) -> ConversationResponse:
    return ConversationResponse(
        id=CONVERSATION_ID,
        tenant_id=TENANT_ID,
        knowledge_base_id=KNOWLEDGE_BASE_ID,
        user_id=USER_ID,
        title=title,
        created_at=CREATED_AT,
        updated_at=UPDATED_AT,
    )


def user_message_response() -> ChatMessageResponse:
    return ChatMessageResponse(
        id=MESSAGE_ID,
        conversation_id=CONVERSATION_ID,
        role="user",
        content="Who is Olly Richards?",
        created_at=CREATED_AT,
    )


def assistant_message_response() -> ChatMessageResponse:
    return ChatMessageResponse(
        id=ASSISTANT_MESSAGE_ID,
        conversation_id=CONVERSATION_ID,
        role="assistant",
        content=(
            "Olly Richards is a language learning "
            "author and educator."
        ),
        created_at=UPDATED_AT,
    )


def chat_answer_response() -> ChatAnswerResponse:
    return ChatAnswerResponse(
        conversation_id=CONVERSATION_ID,
        user_message=user_message_response(),
        assistant_message=assistant_message_response(),
        confidence=ConfidenceResult(
            level=ConfidenceLevel.HIGH,
            score=1.0,
            best_score=5.42,
            score_gap=2.10,
            chunk_count=1,
        ),
        chunks=[
            {
                "document_id": DOCUMENT_ID,
                "chunk_index": 2,
                "text": (
                    "Olly Richards is a language learning "
                    "author and educator."
                ),
                "retrieval_score": 0.91,
                "reranker_score": 5.42,
            }
        ],
    )


# =========================================================
# FAKE CHAT SERVICE
# =========================================================


class FakeChatService:
    """
    Fake ChatService used to test the HTTP/API boundary.

    Conversation persistence, repository behavior, and the
    real RAG pipeline are tested separately.
    """

    last_call: dict | None = None
    error: ValueError | None = None

    def __init__(self, session):
        self.session = session

    async def create_conversation(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
        knowledge_base_id: UUID,
        title: str,
    ):
        if self.__class__.error is not None:
            raise self.__class__.error

        self.__class__.last_call = {
            "operation": "create_conversation",
            "tenant_id": tenant_id,
            "user_id": user_id,
            "knowledge_base_id": knowledge_base_id,
            "title": title,
        }

        return SimpleNamespace(
            id=CONVERSATION_ID,
            tenant_id=TENANT_ID,
            knowledge_base_id=KNOWLEDGE_BASE_ID,
            user_id=USER_ID,
            title=title,
            created_at=CREATED_AT,
            updated_at=UPDATED_AT,
        )

    async def list_conversations(
        self,
        *,
        tenant_id: UUID,
        user_id: UUID,
    ):
        if self.__class__.error is not None:
            raise self.__class__.error

        self.__class__.last_call = {
            "operation": "list_conversations",
            "tenant_id": tenant_id,
            "user_id": user_id,
        }

        return [
            SimpleNamespace(
                id=CONVERSATION_ID,
                tenant_id=TENANT_ID,
                knowledge_base_id=KNOWLEDGE_BASE_ID,
                user_id=USER_ID,
                title="Test conversation",
                created_at=CREATED_AT,
                updated_at=UPDATED_AT,
            )
        ]

    async def get_conversation_detail(
        self,
        *,
        conversation_id: UUID,
        tenant_id: UUID,
        user_id: UUID,
    ):
        if self.__class__.error is not None:
            raise self.__class__.error

        self.__class__.last_call = {
            "operation": "get_conversation_detail",
            "conversation_id": conversation_id,
            "tenant_id": tenant_id,
            "user_id": user_id,
        }

        return ConversationDetailResponse(
            conversation=conversation_response(),
            messages=[
                user_message_response(),
                assistant_message_response(),
            ],
        )

    async def update_conversation_title(
        self,
        *,
        conversation_id: UUID,
        tenant_id: UUID,
        user_id: UUID,
        title: str,
    ):
        if self.__class__.error is not None:
            raise self.__class__.error

        self.__class__.last_call = {
            "operation": "update_conversation_title",
            "conversation_id": conversation_id,
            "tenant_id": tenant_id,
            "user_id": user_id,
            "title": title,
        }

        return SimpleNamespace(
            id=CONVERSATION_ID,
            tenant_id=TENANT_ID,
            knowledge_base_id=KNOWLEDGE_BASE_ID,
            user_id=USER_ID,
            title=title,
            created_at=CREATED_AT,
            updated_at=UPDATED_AT,
        )

    async def delete_conversation(
        self,
        *,
        conversation_id: UUID,
        tenant_id: UUID,
        user_id: UUID,
    ):
        if self.__class__.error is not None:
            raise self.__class__.error

        self.__class__.last_call = {
            "operation": "delete_conversation",
            "conversation_id": conversation_id,
            "tenant_id": tenant_id,
            "user_id": user_id,
        }

    async def get_messages(
        self,
        *,
        conversation_id: UUID,
        tenant_id: UUID,
        user_id: UUID,
    ):
        if self.__class__.error is not None:
            raise self.__class__.error

        self.__class__.last_call = {
            "operation": "get_messages",
            "conversation_id": conversation_id,
            "tenant_id": tenant_id,
            "user_id": user_id,
        }

        return [
            SimpleNamespace(
                id=MESSAGE_ID,
                conversation_id=CONVERSATION_ID,
                role="user",
                content="Who is Olly Richards?",
                created_at=CREATED_AT,
            ),
            SimpleNamespace(
                id=ASSISTANT_MESSAGE_ID,
                conversation_id=CONVERSATION_ID,
                role="assistant",
                content=(
                    "Olly Richards is a language learning "
                    "author and educator."
                ),
                created_at=UPDATED_AT,
            ),
        ]

    async def send_message(
        self,
        *,
        conversation_id: UUID,
        tenant_id: UUID,
        user_id: UUID,
        content: str,
    ):
        if self.__class__.error is not None:
            raise self.__class__.error

        self.__class__.last_call = {
            "operation": "send_message",
            "conversation_id": conversation_id,
            "tenant_id": tenant_id,
            "user_id": user_id,
            "content": content,
        }

        return chat_answer_response()


# =========================================================
# FIXTURES
# =========================================================


@pytest.fixture(autouse=True)
def override_dependencies(monkeypatch):
    """
    Replace infrastructure dependencies so these tests only
    exercise the Chat HTTP/API boundary.
    """

    fake_session = FakeSession()

    async def fake_current_user():
        return SimpleNamespace(id=USER_ID)

    async def fake_membership():
        return object()

    async def fake_session_dependency():
        return fake_session

    app.dependency_overrides[
        get_current_user
    ] = fake_current_user

    app.dependency_overrides[
        require_tenant_member
    ] = fake_membership

    app.dependency_overrides[
        get_db_session
    ] = fake_session_dependency

    monkeypatch.setattr(
        "app.modules.chat.router.ChatService",
        FakeChatService,
    )

    FakeChatService.last_call = None
    FakeChatService.error = None

    yield

    app.dependency_overrides.clear()


# =========================================================
# CREATE CONVERSATION
# =========================================================


@pytest.mark.asyncio
async def test_create_conversation_returns_created_conversation():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.post(
            "/api/v1/chat/conversations",
            params={
                "tenant_id": str(TENANT_ID),
            },
            json={
                "knowledge_base_id": str(KNOWLEDGE_BASE_ID),
                "title": "My first conversation",
            },
        )

    assert response.status_code == 201

    data = response.json()

    assert data["id"] == str(CONVERSATION_ID)
    assert data["tenant_id"] == str(TENANT_ID)
    assert data["knowledge_base_id"] == str(KNOWLEDGE_BASE_ID)
    assert data["user_id"] == str(USER_ID)
    assert data["title"] == "My first conversation"

    assert FakeChatService.last_call == {
        "operation": "create_conversation",
        "tenant_id": TENANT_ID,
        "user_id": USER_ID,
        "knowledge_base_id": KNOWLEDGE_BASE_ID,
        "title": "My first conversation",
    }


@pytest.mark.asyncio
async def test_create_conversation_uses_default_title():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.post(
            "/api/v1/chat/conversations",
            params={
                "tenant_id": str(TENANT_ID),
            },
            json={
                "knowledge_base_id": str(KNOWLEDGE_BASE_ID),
            },
        )

    assert response.status_code == 201
    assert response.json()["title"] == "New conversation"


# =========================================================
# LIST CONVERSATIONS
# =========================================================


@pytest.mark.asyncio
async def test_list_conversations_returns_user_conversations():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.get(
            "/api/v1/chat/conversations",
            params={
                "tenant_id": str(TENANT_ID),
            },
        )

    assert response.status_code == 200

    data = response.json()

    assert len(data["conversations"]) == 1
    assert data["conversations"][0]["id"] == str(
        CONVERSATION_ID
    )

    assert FakeChatService.last_call == {
        "operation": "list_conversations",
        "tenant_id": TENANT_ID,
        "user_id": USER_ID,
    }


# =========================================================
# GET CONVERSATION
# =========================================================


@pytest.mark.asyncio
async def test_get_conversation_returns_detail_with_messages():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.get(
            f"/api/v1/chat/conversations/{CONVERSATION_ID}",
            params={
                "tenant_id": str(TENANT_ID),
            },
        )

    assert response.status_code == 200

    data = response.json()

    assert data["conversation"]["id"] == str(
        CONVERSATION_ID
    )

    assert len(data["messages"]) == 2
    assert data["messages"][0]["role"] == "user"
    assert data["messages"][1]["role"] == "assistant"

    assert FakeChatService.last_call == {
        "operation": "get_conversation_detail",
        "conversation_id": CONVERSATION_ID,
        "tenant_id": TENANT_ID,
        "user_id": USER_ID,
    }


# =========================================================
# UPDATE CONVERSATION
# =========================================================


@pytest.mark.asyncio
async def test_update_conversation_title_returns_updated_conversation():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.patch(
            f"/api/v1/chat/conversations/{CONVERSATION_ID}",
            params={
                "tenant_id": str(TENANT_ID),
            },
            json={
                "title": "Updated conversation",
            },
        )

    assert response.status_code == 200

    data = response.json()

    assert data["title"] == "Updated conversation"

    assert FakeChatService.last_call == {
        "operation": "update_conversation_title",
        "conversation_id": CONVERSATION_ID,
        "tenant_id": TENANT_ID,
        "user_id": USER_ID,
        "title": "Updated conversation",
    }


# =========================================================
# DELETE CONVERSATION
# =========================================================


@pytest.mark.asyncio
async def test_delete_conversation_returns_no_content():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.delete(
            f"/api/v1/chat/conversations/{CONVERSATION_ID}",
            params={
                "tenant_id": str(TENANT_ID),
            },
        )

    assert response.status_code == 204
    assert response.content == b""

    assert FakeChatService.last_call == {
        "operation": "delete_conversation",
        "conversation_id": CONVERSATION_ID,
        "tenant_id": TENANT_ID,
        "user_id": USER_ID,
    }


# =========================================================
# GET MESSAGES
# =========================================================


@pytest.mark.asyncio
async def test_get_messages_returns_conversation_messages():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.get(
            f"/api/v1/chat/conversations/{CONVERSATION_ID}/messages",
            params={
                "tenant_id": str(TENANT_ID),
            },
        )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 2

    assert data[0]["id"] == str(MESSAGE_ID)
    assert data[0]["role"] == "user"

    assert data[1]["id"] == str(ASSISTANT_MESSAGE_ID)
    assert data[1]["role"] == "assistant"

    assert FakeChatService.last_call == {
        "operation": "get_messages",
        "conversation_id": CONVERSATION_ID,
        "tenant_id": TENANT_ID,
        "user_id": USER_ID,
    }


# =========================================================
# SEND MESSAGE
# =========================================================


@pytest.mark.asyncio
async def test_send_message_returns_answer_and_sources():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.post(
            f"/api/v1/chat/conversations/{CONVERSATION_ID}/messages",
            params={
                "tenant_id": str(TENANT_ID),
            },
            json={
                "content": "Who is Olly Richards?",
            },
        )

    assert response.status_code == 200

    data = response.json()

    assert data["conversation_id"] == str(
        CONVERSATION_ID
    )

    assert data["user_message"]["role"] == "user"
    assert data["user_message"]["content"] == (
        "Who is Olly Richards?"
    )

    assert data["assistant_message"]["role"] == "assistant"
    assert data["assistant_message"]["content"] == (
        "Olly Richards is a language learning "
        "author and educator."
    )

    assert data["confidence"]["level"] == "high"
    assert data["confidence"]["score"] == 1.0
    assert data["confidence"]["best_score"] == 5.42
    assert data["confidence"]["score_gap"] == 2.10
    assert data["confidence"]["chunk_count"] == 1

    assert len(data["chunks"]) == 1

    chunk = data["chunks"][0]

    assert chunk["document_id"] == str(DOCUMENT_ID)
    assert chunk["chunk_index"] == 2
    assert chunk["retrieval_score"] == 0.91
    assert chunk["reranker_score"] == 5.42

    assert FakeChatService.last_call == {
        "operation": "send_message",
        "conversation_id": CONVERSATION_ID,
        "tenant_id": TENANT_ID,
        "user_id": USER_ID,
        "content": "Who is Olly Richards?",
    }


@pytest.mark.asyncio
async def test_send_message_strips_content_before_service_call():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.post(
            f"/api/v1/chat/conversations/{CONVERSATION_ID}/messages",
            params={
                "tenant_id": str(TENANT_ID),
            },
            json={
                "content": "  Who is Olly Richards?  ",
            },
        )

    assert response.status_code == 200

    assert FakeChatService.last_call == {
        "operation": "send_message",
        "conversation_id": CONVERSATION_ID,
        "tenant_id": TENANT_ID,
        "user_id": USER_ID,
        "content": "Who is Olly Richards?",
    }


# =========================================================
# VALIDATION
# =========================================================


@pytest.mark.asyncio
async def test_send_message_rejects_empty_content():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.post(
            f"/api/v1/chat/conversations/{CONVERSATION_ID}/messages",
            params={
                "tenant_id": str(TENANT_ID),
            },
            json={
                "content": "",
            },
        )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_send_message_rejects_content_over_max_length():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.post(
            f"/api/v1/chat/conversations/{CONVERSATION_ID}/messages",
            params={
                "tenant_id": str(TENANT_ID),
            },
            json={
                "content": "x" * 10001,
            },
        )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_create_conversation_rejects_empty_title():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.post(
            "/api/v1/chat/conversations",
            params={
                "tenant_id": str(TENANT_ID),
            },
            json={
                "knowledge_base_id": str(KNOWLEDGE_BASE_ID),
                "title": "",
            },
        )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_update_conversation_rejects_empty_title():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.patch(
            f"/api/v1/chat/conversations/{CONVERSATION_ID}",
            params={
                "tenant_id": str(TENANT_ID),
            },
            json={
                "title": "",
            },
        )

    assert response.status_code == 422


# =========================================================
# ERROR MAPPING
# =========================================================


@pytest.mark.asyncio
async def test_get_conversation_maps_not_found_to_404():
    FakeChatService.error = ValueError(
        "Conversation not found"
    )

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.get(
            f"/api/v1/chat/conversations/{CONVERSATION_ID}",
            params={
                "tenant_id": str(TENANT_ID),
            },
        )

    assert response.status_code == 404
    assert response.json()["detail"] == "Conversation not found"


@pytest.mark.asyncio
async def test_update_conversation_maps_not_found_to_404():
    FakeChatService.error = ValueError(
        "Conversation not found"
    )

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.patch(
            f"/api/v1/chat/conversations/{CONVERSATION_ID}",
            params={
                "tenant_id": str(TENANT_ID),
            },
            json={
                "title": "Updated",
            },
        )

    assert response.status_code == 404
    assert response.json()["detail"] == "Conversation not found"


@pytest.mark.asyncio
async def test_delete_conversation_maps_not_found_to_404():
    FakeChatService.error = ValueError(
        "Conversation not found"
    )

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.delete(
            f"/api/v1/chat/conversations/{CONVERSATION_ID}",
            params={
                "tenant_id": str(TENANT_ID),
            },
        )

    assert response.status_code == 404
    assert response.json()["detail"] == "Conversation not found"


@pytest.mark.asyncio
async def test_get_messages_maps_not_found_to_404():
    FakeChatService.error = ValueError(
        "Conversation not found"
    )

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.get(
            f"/api/v1/chat/conversations/{CONVERSATION_ID}/messages",
            params={
                "tenant_id": str(TENANT_ID),
            },
        )

    assert response.status_code == 404
    assert response.json()["detail"] == "Conversation not found"


@pytest.mark.asyncio
async def test_send_message_maps_service_value_error_to_400():
    FakeChatService.error = ValueError(
        "Conversation not found"
    )

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.post(
            f"/api/v1/chat/conversations/{CONVERSATION_ID}/messages",
            params={
                "tenant_id": str(TENANT_ID),
            },
            json={
                "content": "Who is Olly Richards?",
            },
        )

    assert response.status_code == 400
    assert response.json()["detail"] == "Conversation not found"