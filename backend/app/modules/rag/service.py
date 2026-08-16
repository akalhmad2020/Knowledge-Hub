from dataclasses import dataclass
from uuid import UUID

from ollama import AsyncClient

from app.infrastructure.llm.prompt_builder import RAGPromptBuilder
from app.infrastructure.reranker.service import (
    RerankerService,
)
from app.modules.rag.confidence import (
    ConfidenceEvaluator,
    ConfidenceResult,
)
from app.modules.rag.context import (
    ContextManager,
)
from app.modules.retrieval.relevance import (
    RelevanceDecision,
    RelevancePolicy,
)
from app.modules.retrieval.service import (
    RetrievedChunk,
    RetrieverService,
)


@dataclass
class RAGContext:
    """
    Everything required to generate an answer.

    This object represents the result of the complete
    retrieval stage before calling the LLM.
    """

    question: str

    chunks: list[RetrievedChunk]

    context: str

    best_rerank_score: float | None

    score_gap: float | None

    relevance_threshold: float | None

    confidence: ConfidenceResult


@dataclass
class RAGResult:
    """
    Final result returned by the RAG pipeline.
    """

    question: str

    answer: str

    chunks: list[RetrievedChunk]

    confidence: ConfidenceResult


class RAGService:
    """
    Orchestrates the complete RAG pipeline.

    Pipeline:

        Question
            ↓
        Embedding
            ↓
        Qdrant Retrieval
            ↓
        Candidate Chunks
            ↓
        Cross-Encoder Reranking
            ↓
        Relevance Policy
            ↓
        Confidence Evaluation
            ↓
        Context Management
            ↓
        Prompt Builder
            ↓
        Ollama
            ↓
        Answer
    """

    def __init__(
        self,
        *,
        retriever: RetrieverService | None = None,
        reranker: RerankerService | None = None,
        relevance_policy: RelevancePolicy | None = None,
        confidence_evaluator: ConfidenceEvaluator | None = None,
        context_manager: ContextManager | None = None,
        prompt_builder: RAGPromptBuilder | None = None,
        ollama_client: AsyncClient | None = None,
        model: str = "qwen2.5:3b",
    ):
        self.retriever = (
            retriever
            or RetrieverService()
        )

        self.reranker = (
            reranker
            or RerankerService()
        )

        self.relevance_policy = (
            relevance_policy
            or RelevancePolicy(
                minimum_score=0.0,
                max_chunks=5,
                absolute_margin=1.5,
                relative_margin=0.35,
                gap_multiplier=0.50,
            )
        )

        self.confidence_evaluator = (
            confidence_evaluator
            or ConfidenceEvaluator()
        )

        self.context_manager = (
            context_manager
            or ContextManager(
                max_chunks=5,
                max_characters=12000,
            )
        )

        self.prompt_builder = (
            prompt_builder
            or RAGPromptBuilder()
        )

        self.ollama = (
            ollama_client
            or AsyncClient(
                host="http://127.0.0.1:11434"
            )
        )

        self.model = model

    # ==================================================
    # RETRIEVE CONTEXT
    # ==================================================

    async def retrieve_context(
        self,
        *,
        question: str,
        tenant_id: UUID,
        knowledge_base_id: UUID,
        retrieval_k: int = 20,
        final_k: int = 5,
    ) -> RAGContext:

        question = question.strip()

        if not question:
            raise ValueError(
                "Question cannot be empty"
            )

        if retrieval_k <= 0:
            raise ValueError(
                "retrieval_k must be greater than zero"
            )

        if final_k <= 0:
            raise ValueError(
                "final_k must be greater than zero"
            )

        if final_k > retrieval_k:
            raise ValueError(
                "final_k cannot be greater than retrieval_k"
            )

        # ==================================================
        # 1. Retrieve candidates from Qdrant
        # ==================================================

        chunks = await self.retriever.retrieve(
            query=question,
            tenant_id=tenant_id,
            knowledge_base_id=knowledge_base_id,
            retrieval_k=retrieval_k,
        )

        if not chunks:
            raise ValueError(
                "No candidate context found"
            )

        # ==================================================
        # 2. Rerank candidates
        # ==================================================

        reranked_chunks = self.reranker.rerank(
            query=question,
            chunks=chunks,
        )

        if not reranked_chunks:
            raise ValueError(
                "No chunks available after reranking"
            )

        # ==================================================
        # 3. Relevance filtering
        # ==================================================

        relevance: RelevanceDecision = (
            self.relevance_policy.filter(
                reranked_chunks
            )
        )

        # ==================================================
        # 4. Confidence evaluation
        # ==================================================

        confidence = (
            self.confidence_evaluator.evaluate(
                relevance
            )
        )

        # ==================================================
        # 5. No-answer condition
        # ==================================================

        if not confidence.can_answer:

            return RAGContext(
                question=question,
                chunks=[],
                context="",
                best_rerank_score=(
                    relevance.best_score
                    if relevance.best_score
                    else None
                ),
                score_gap=(
                    relevance.score_gap
                    if relevance.score_gap
                    else None
                ),
                relevance_threshold=(
                    relevance.threshold
                ),
                confidence=confidence,
            )

        # ==================================================
        # 6. Context management
        # ==================================================

        context_result = (
            self.context_manager.build(
                relevance.accepted
            )
        )

        if not context_result.chunks:

            return RAGContext(
                question=question,
                chunks=[],
                context="",
                best_rerank_score=(
                    relevance.best_score
                ),
                score_gap=(
                    relevance.score_gap
                ),
                relevance_threshold=(
                    relevance.threshold
                ),
                confidence=confidence,
            )

        # ==================================================
        # 7. Return complete retrieval context
        # ==================================================

        return RAGContext(
            question=question,
            chunks=context_result.chunks,
            context=context_result.context,
            best_rerank_score=(
                relevance.best_score
            ),
            score_gap=(
                relevance.score_gap
            ),
            relevance_threshold=(
                relevance.threshold
            ),
            confidence=confidence,
        )

    # ==================================================
    # ANSWER
    # ==================================================

    async def answer(
        self,
        *,
        question: str,
        tenant_id: UUID,
        knowledge_base_id: UUID,
        retrieval_k: int = 20,
        final_k: int = 5,
    ) -> RAGResult:

        rag_context = (
            await self.retrieve_context(
                question=question,
                tenant_id=tenant_id,
                knowledge_base_id=knowledge_base_id,
                retrieval_k=retrieval_k,
                final_k=final_k,
            )
        )

        # ==================================================
        # NO ANSWER
        # ==================================================

        if not rag_context.confidence.can_answer:

            return RAGResult(
                question=rag_context.question,
                answer=(
                    "I don't have enough relevant "
                    "information in the provided "
                    "documents to answer this question."
                ),
                chunks=[],
                confidence=rag_context.confidence,
            )

        # ==================================================
        # Build prompt
        # ==================================================

        prompt = self._build_prompt(
            question=rag_context.question,
            context=rag_context.context,
        )

        # ==================================================
        # Generate answer
        # ==================================================

        response = await self.ollama.chat(
            model=self.model,
            messages=[
                {
                    "role": "system",
                    "content": prompt["system"],
                },
                {
                    "role": "user",
                    "content": prompt["user"],
                },
            ],
        )

        answer = (
            response["message"]["content"]
            .strip()
        )

        # ==================================================
        # Return result
        # ==================================================

        return RAGResult(
            question=rag_context.question,
            answer=answer,
            chunks=rag_context.chunks,
            confidence=rag_context.confidence,
        )

    # ==================================================
    # PROMPT
    # ==================================================

    def _build_prompt(
        self,
        *,
        question: str,
        context: str,
    ) -> dict[str, str]:

        return self.prompt_builder.build(
            question=question,
            context=context,
        )