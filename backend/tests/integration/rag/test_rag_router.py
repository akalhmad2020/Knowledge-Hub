from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient

from app.api.dependencies import require_tenant_member
from app.infrastructure.database.session import get_db_session
from app.main import app
from app.modules.rag.confidence import (
    ConfidenceLevel,
    ConfidenceResult,
)
from app.modules.rag.service import RAGResult

TENANT_ID = UUID(
    "a750a086-4e2f-4176-8485-c56281c9a6e0"
)

KNOWLEDGE_BASE_ID = UUID(
    "91c0400a-06d5-4d40-b9b8-b825d0bfbb7b"
)

DOCUMENT_ID = UUID(
    "11111111-1111-1111-1111-111111111111"
)


class FakeRAGService:
    """
    Fake RAG service used to test the HTTP/API layer.

    The real retrieval, reranking, confidence,
    context, and Ollama behavior are tested elsewhere.
    """

    last_call: dict | None = None

    def __init__(self, *args, **kwargs):
        pass

    async def answer(
        self,
        *,
        question: str,
        tenant_id: UUID,
        knowledge_base_id: UUID,
        retrieval_k: int,
        final_k: int,
    ) -> RAGResult:

        self.__class__.last_call = {
            "question": question,
            "tenant_id": tenant_id,
            "knowledge_base_id": knowledge_base_id,
            "retrieval_k": retrieval_k,
            "final_k": final_k,
        }

        return RAGResult(
            question=question.strip(),
            answer="Olly Richards is a language learning author and educator.",
            chunks=[
                type(
                    "FakeChunk",
                    (),
                    {
                        "document_id": DOCUMENT_ID,
                        "chunk_index": 2,
                        "text": (
                            "Olly Richards is a language learning "
                            "author and educator."
                        ),
                        "retrieval_score": 0.91,
                        "reranker_score": 5.42,
                    },
                )()
            ],
            confidence=ConfidenceResult(
                level=ConfidenceLevel.HIGH,
                score=1.0,
                best_score=5.42,
                score_gap=2.10,
                chunk_count=1,
            ),
        )


@pytest.fixture(autouse=True)
def override_dependencies(monkeypatch):
    """
    Replace infrastructure dependencies so these tests
    only exercise the RAG HTTP/API boundary.
    """

    async def fake_membership():
        return object()

    async def fake_session():
        return None

    app.dependency_overrides[
        require_tenant_member
    ] = fake_membership

    app.dependency_overrides[
        get_db_session
    ] = fake_session

    monkeypatch.setattr(
        "app.modules.rag.router.RAGService",
        FakeRAGService,
    )

    FakeRAGService.last_call = None

    yield

    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_rag_query_returns_answer_and_sources():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/api/v1/rag/query",
            params={
                "tenant_id": str(TENANT_ID),
            },
            json={
                "knowledge_base_id": str(
                    KNOWLEDGE_BASE_ID
                ),
                "question": "Who is Olly Richards?",
                "retrieval_k": 20,
                "final_k": 5,
            },
        )

    assert response.status_code == 200

    data = response.json()

    assert data["question"] == "Who is Olly Richards?"

    assert (
        data["answer"]
        == "Olly Richards is a language learning author and educator."
    )

    assert data["confidence"]["level"] == "high"
    assert data["confidence"]["score"] == 1.0
    assert data["confidence"]["best_score"] == 5.42
    assert data["confidence"]["score_gap"] == 2.10
    assert data["confidence"]["chunk_count"] == 1

    assert len(data["chunks"]) == 1

    chunk = data["chunks"][0]

    assert chunk["document_id"] == str(
        DOCUMENT_ID
    )

    assert chunk["chunk_index"] == 2

    assert (
        chunk["text"]
        == "Olly Richards is a language learning author and educator."
    )

    assert chunk["retrieval_score"] == 0.91
    assert chunk["reranker_score"] == 5.42


@pytest.mark.asyncio
async def test_rag_query_passes_parameters_to_service():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/api/v1/rag/query",
            params={
                "tenant_id": str(TENANT_ID),
            },
            json={
                "knowledge_base_id": str(
                    KNOWLEDGE_BASE_ID
                ),
                "question": "Who is Olly Richards?",
                "retrieval_k": 15,
                "final_k": 3,
            },
        )

    assert response.status_code == 200

    assert FakeRAGService.last_call == {
        "question": "Who is Olly Richards?",
        "tenant_id": TENANT_ID,
        "knowledge_base_id": KNOWLEDGE_BASE_ID,
        "retrieval_k": 15,
        "final_k": 3,
    }


@pytest.mark.asyncio
async def test_rag_query_rejects_empty_question():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/api/v1/rag/query",
            params={
                "tenant_id": str(TENANT_ID),
            },
            json={
                "knowledge_base_id": str(
                    KNOWLEDGE_BASE_ID
                ),
                "question": "",
            },
        )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_rag_query_rejects_invalid_retrieval_k():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/api/v1/rag/query",
            params={
                "tenant_id": str(TENANT_ID),
            },
            json={
                "knowledge_base_id": str(
                    KNOWLEDGE_BASE_ID
                ),
                "question": "Who is Olly Richards?",
                "retrieval_k": 0,
            },
        )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_rag_query_rejects_invalid_final_k():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/api/v1/rag/query",
            params={
                "tenant_id": str(TENANT_ID),
            },
            json={
                "knowledge_base_id": str(
                    KNOWLEDGE_BASE_ID
                ),
                "question": "Who is Olly Richards?",
                "final_k": 0,
            },
        )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_rag_query_rejects_final_k_greater_than_retrieval_k():
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:

        response = await client.post(
            "/api/v1/rag/query",
            params={
                "tenant_id": str(TENANT_ID),
            },
            json={
                "knowledge_base_id": str(
                    KNOWLEDGE_BASE_ID
                ),
                "question": "Who is Olly Richards?",
                "retrieval_k": 5,
                "final_k": 10,
            },
        )

    assert response.status_code == 422