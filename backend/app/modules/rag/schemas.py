from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.rag.confidence import ConfidenceLevel


class RAGQueryRequest(BaseModel):
    knowledge_base_id: UUID

    question: str = Field(
        min_length=1,
        max_length=10000,
    )

    retrieval_k: int = Field(
        default=20,
        gt=0,
        le=100,
    )

    final_k: int = Field(
        default=5,
        gt=0,
        le=20,
    )

    @model_validator(mode="after")
    def validate_k_values(self) -> "RAGQueryRequest":
        if self.final_k > self.retrieval_k:
            raise ValueError(
                "final_k cannot be greater than retrieval_k"
            )

        return self


class RAGConfidenceResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
    )

    level: ConfidenceLevel
    score: float
    best_score: float
    score_gap: float
    chunk_count: int


class RAGChunkResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
    )

    document_id: UUID
    chunk_index: int
    text: str
    retrieval_score: float
    reranker_score: float | None


class RAGQueryResponse(BaseModel):
    question: str
    answer: str
    confidence: RAGConfidenceResponse
    chunks: list[RAGChunkResponse]
    