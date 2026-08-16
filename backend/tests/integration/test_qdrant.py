from uuid import uuid4

import pytest

from app.infrastructure.vector_store.qdrant import QdrantService


@pytest.fixture
def qdrant() -> QdrantService:
    return QdrantService()


def test_qdrant_collection(qdrant: QdrantService) -> None:
    qdrant.ensure_collection()

    collections = qdrant.client.get_collections()

    names = {
        collection.name
        for collection in collections.collections
    }

    assert qdrant.COLLECTION_NAME in names


def test_qdrant_upsert_and_search(
    qdrant: QdrantService,
) -> None:
    tenant_id = uuid4()
    knowledge_base_id = uuid4()
    document_id = uuid4()
    chunk_id = uuid4()

    embedding = [0.1] * 384

    qdrant.upsert_embedding(
        point_id=chunk_id,
        embedding=embedding,
        tenant_id=tenant_id,
        knowledge_base_id=knowledge_base_id,
        document_id=document_id,
        chunk_index=0,
        text="This is a test chunk.",
    )

    results = qdrant.search(
        embedding,
        tenant_id=tenant_id,
        knowledge_base_id=knowledge_base_id,
        limit=5,
    )

    assert results

    result = results[0]

    assert str(result.id) == str(chunk_id)

    assert result.payload is not None

    assert result.payload["tenant_id"] == str(
        tenant_id
    )

    assert result.payload[
        "knowledge_base_id"
    ] == str(knowledge_base_id)

    assert result.payload[
        "document_id"
    ] == str(document_id)

    assert result.payload[
        "chunk_id"
    ] == str(chunk_id)

    assert result.payload[
        "chunk_index"
    ] == 0

    assert result.payload[
        "text"
    ] == "This is a test chunk."


def test_qdrant_tenant_isolation(
    qdrant: QdrantService,
) -> None:
    tenant_a = uuid4()
    tenant_b = uuid4()

    knowledge_base_id = uuid4()
    document_id = uuid4()

    embedding = [0.2] * 384

    qdrant.upsert_embedding(
        point_id=uuid4(),
        embedding=embedding,
        tenant_id=tenant_a,
        knowledge_base_id=knowledge_base_id,
        document_id=document_id,
        chunk_index=0,
        text="Tenant A document.",
    )

    results = qdrant.search(
        embedding,
        tenant_id=tenant_b,
        knowledge_base_id=knowledge_base_id,
        limit=10,
    )

    assert all(
        result.payload["tenant_id"]
        == str(tenant_b)
        for result in results
    )


def test_qdrant_knowledge_base_isolation(
    qdrant: QdrantService,
) -> None:
    tenant_id = uuid4()

    knowledge_base_a = uuid4()
    knowledge_base_b = uuid4()

    document_id = uuid4()

    embedding = [0.3] * 384

    qdrant.upsert_embedding(
        point_id=uuid4(),
        embedding=embedding,
        tenant_id=tenant_id,
        knowledge_base_id=knowledge_base_a,
        document_id=document_id,
        chunk_index=0,
        text="Knowledge base A.",
    )

    results = qdrant.search(
        embedding,
        tenant_id=tenant_id,
        knowledge_base_id=knowledge_base_b,
        limit=10,
    )

    assert all(
        result.payload["knowledge_base_id"]
        == str(knowledge_base_b)
        for result in results
    )


def test_qdrant_count_by_document(
    qdrant: QdrantService,
) -> None:
    tenant_id = uuid4()
    knowledge_base_id = uuid4()
    document_id = uuid4()

    for index in range(3):
        qdrant.upsert_embedding(
            point_id=uuid4(),
            embedding=[0.4] * 384,
            tenant_id=tenant_id,
            knowledge_base_id=knowledge_base_id,
            document_id=document_id,
            chunk_index=index,
            text=f"Chunk {index}",
        )

    count = qdrant.count_by_document(
        document_id=document_id,
        tenant_id=tenant_id,
        knowledge_base_id=knowledge_base_id,
    )

    assert count == 3


def test_qdrant_delete_document(
    qdrant: QdrantService,
) -> None:
    tenant_id = uuid4()
    knowledge_base_id = uuid4()
    document_id = uuid4()

    for index in range(3):
        qdrant.upsert_embedding(
            point_id=uuid4(),
            embedding=[0.5] * 384,
            tenant_id=tenant_id,
            knowledge_base_id=knowledge_base_id,
            document_id=document_id,
            chunk_index=index,
            text=f"Chunk {index}",
        )

    before = qdrant.count_by_document(
        document_id=document_id,
        tenant_id=tenant_id,
        knowledge_base_id=knowledge_base_id,
    )

    assert before == 3

    qdrant.delete_by_document(
        document_id=document_id,
        tenant_id=tenant_id,
        knowledge_base_id=knowledge_base_id,
    )

    after = qdrant.count_by_document(
        document_id=document_id,
        tenant_id=tenant_id,
        knowledge_base_id=knowledge_base_id,
    )

    assert after == 0


def test_qdrant_rejects_invalid_embedding(
    qdrant: QdrantService,
) -> None:
    with pytest.raises(ValueError):
        qdrant.upsert_embedding(
            point_id=uuid4(),
            embedding=[0.1] * 100,
            tenant_id=uuid4(),
            knowledge_base_id=uuid4(),
            document_id=uuid4(),
            chunk_index=0,
            text="Invalid embedding.",
        )