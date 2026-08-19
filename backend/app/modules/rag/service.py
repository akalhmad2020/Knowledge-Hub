import asyncio
import logging
from dataclasses import dataclass
from time import perf_counter
from uuid import UUID

import httpx
from ollama import AsyncClient

from app.core.config import get_settings
from app.infrastructure.embeddings.service import EmbeddingService
from app.infrastructure.llm.prompt_builder import RAGPromptBuilder
from app.infrastructure.reranker.service import (
    RerankerService,
    get_reranker_service,
)
from app.infrastructure.vector_store.qdrant import QdrantService
from app.modules.rag.confidence import (
    ConfidenceEvaluator,
    ConfidenceResult,
)
from app.modules.rag.context import ContextManager
from app.modules.retrieval.relevance import (
    RelevanceDecision,
    RelevancePolicy,
)
from app.modules.retrieval.service import (
    RetrievedChunk,
    RetrieverService,
)


logger = logging.getLogger(__name__)


# =====================================================================
# RAG RESULT MODELS
# =====================================================================


@dataclass(frozen=True)
class RAGContext:
    """
    Complete retrieval-stage result before LLM generation.
    """

    question: str

    chunks: list[RetrievedChunk]

    context: str

    best_rerank_score: float | None

    score_gap: float | None

    relevance_threshold: float | None

    confidence: ConfidenceResult


@dataclass(frozen=True)
class RAGResult:
    """
    Final result returned by the RAG pipeline.
    """

    question: str

    answer: str

    chunks: list[RetrievedChunk]

    confidence: ConfidenceResult


# =====================================================================
# PROCESS-LEVEL HEAVY SERVICES
# =====================================================================
#
# These services contain / depend on ML models.
#
# They MUST NOT be recreated for every request.
#
# API currently runs with a single Uvicorn worker, so process-level
# singletons are appropriate here.
# =====================================================================


_DEFAULT_EMBEDDING_SERVICE: EmbeddingService | None = None
_DEFAULT_VECTOR_STORE: QdrantService | None = None
_DEFAULT_RETRIEVER: RetrieverService | None = None


def _get_default_retriever() -> RetrieverService:
    """
    Return the process-level RetrieverService.

    The RetrieverService uses EmbeddingService, which owns the
    SentenceTransformer model.

    Therefore all three services are created once and reused.
    """

    global _DEFAULT_EMBEDDING_SERVICE
    global _DEFAULT_VECTOR_STORE
    global _DEFAULT_RETRIEVER

    if _DEFAULT_RETRIEVER is None:
        if _DEFAULT_EMBEDDING_SERVICE is None:
            _DEFAULT_EMBEDDING_SERVICE = EmbeddingService()

        if _DEFAULT_VECTOR_STORE is None:
            _DEFAULT_VECTOR_STORE = QdrantService()

        _DEFAULT_RETRIEVER = RetrieverService(
            embedding_service=_DEFAULT_EMBEDDING_SERVICE,
            vector_store=_DEFAULT_VECTOR_STORE,
        )

    return _DEFAULT_RETRIEVER


# =====================================================================
# PROCESS-LEVEL LLM CONCURRENCY CONTROL
# =====================================================================
#
# Ollama is running outside the API container through:
#
#     http://host.docker.internal:11434
#
# The direct connectivity test from inside the API container succeeds.
#
# The observed failure is:
#
#     httpx.RemoteProtocolError:
#     Server disconnected without sending a response.
#
# Serialize LLM generation requests in this API process. This avoids
# putting multiple expensive qwen2.5:3b generations through the same
# local Ollama instance at the same time.
# =====================================================================


_LLM_GENERATION_LOCK = asyncio.Lock()


# =====================================================================
# LLM CONFIGURATION
# =====================================================================


_LLM_TIMEOUT_SECONDS = 180.0

# One retry is intentional.
#
# The first failure can happen when the underlying HTTP connection
# becomes stale or Ollama closes the connection without returning
# response headers.
#
# The retry creates a completely new AsyncClient/HTTP connection.
_LLM_MAX_ATTEMPTS = 2


# =====================================================================
# RAG SERVICE
# =====================================================================


class RAGService:
    """
    Orchestrates the complete RAG pipeline.

    Heavy ML services are process-level singletons.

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
        Relevance Filtering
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

    NO_ANSWER_MESSAGE = (
        "I don't have enough relevant information in the "
        "provided documents to answer this question."
    )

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
        model: str | None = None,
    ) -> None:
        settings = get_settings()

        # =============================================================
        # Heavy services
        # =============================================================

        self.retriever = (
            retriever
            if retriever is not None
            else _get_default_retriever()
        )

        self.reranker = (
            reranker
            if reranker is not None
            else get_reranker_service()
        )

        # =============================================================
        # Lightweight services
        # =============================================================

        self.relevance_policy = (
            relevance_policy
            if relevance_policy is not None
            else RelevancePolicy(
                minimum_score=-4.0,
                max_chunks=5,
                absolute_margin=1.5,
                relative_margin=0.35,
                gap_multiplier=0.50,
            )
        )

        self.confidence_evaluator = (
            confidence_evaluator
            if confidence_evaluator is not None
            else ConfidenceEvaluator()
        )

        self.context_manager = (
            context_manager
            if context_manager is not None
            else ContextManager(
                max_chunks=5,
                max_characters=12000,
            )
        )

        self.prompt_builder = (
            prompt_builder
            if prompt_builder is not None
            else RAGPromptBuilder()
        )

        # =============================================================
        # Ollama
        # =============================================================

        self.ollama_host = settings.ollama_host

        self.ollama = (
            ollama_client
            if ollama_client is not None
            else self._create_ollama_client()
        )

        self.model = model or settings.ollama_model

    # =================================================================
    # OLLAMA CLIENT
    # =================================================================

    def _create_ollama_client(self) -> AsyncClient:
        """
        Create an Ollama AsyncClient using the configured host.

        The timeout is intentionally generous because local LLM
        generation can take several seconds, especially when the
        model needs to be loaded.
        """

        return AsyncClient(
            host=self.ollama_host,
            timeout=_LLM_TIMEOUT_SECONDS,
        )

    async def _generate_with_ollama(
        self,
        *,
        system: str,
        user: str,
    ) -> object:
        """
        Generate an answer from Ollama robustly.

        Protection mechanisms:

        1. Serialize generation requests.
        2. Reuse the normal configured client first.
        3. On RemoteProtocolError, create a fresh AsyncClient.
        4. Retry once.
        5. Preserve the original exception if all attempts fail.

        The lock is process-level because the API currently runs with
        a single Uvicorn worker.
        """

        async with _LLM_GENERATION_LOCK:
            last_error: Exception | None = None

            for attempt in range(1, _LLM_MAX_ATTEMPTS + 1):
                client = self.ollama

                try:
                    logger.info(
                        "LLM generation start | "
                        "attempt=%d/%d "
                        "model=%s "
                        "host=%s",
                        attempt,
                        _LLM_MAX_ATTEMPTS,
                        self.model,
                        self.ollama_host,
                    )

                    response = await client.chat(
                        model=self.model,
                        messages=[
                            {
                                "role": "system",
                                "content": system,
                            },
                            {
                                "role": "user",
                                "content": user,
                            },
                        ],
                        keep_alive="30m",
                    )

                    logger.info(
                        "LLM generation success | "
                        "attempt=%d/%d "
                        "model=%s",
                        attempt,
                        _LLM_MAX_ATTEMPTS,
                        self.model,
                    )

                    return response

                except httpx.RemoteProtocolError as exc:
                    last_error = exc

                    logger.warning(
                        "Ollama RemoteProtocolError | "
                        "attempt=%d/%d "
                        "model=%s "
                        "host=%s "
                        "error=%s",
                        attempt,
                        _LLM_MAX_ATTEMPTS,
                        self.model,
                        self.ollama_host,
                        exc,
                        exc_info=True,
                    )

                    if attempt >= _LLM_MAX_ATTEMPTS:
                        raise

                    # -------------------------------------------------
                    # IMPORTANT:
                    # Throw away the potentially stale HTTP connection.
                    # -------------------------------------------------

                    self.ollama = self._create_ollama_client()

                    logger.info(
                        "Created fresh Ollama client for retry | "
                        "host=%s "
                        "model=%s",
                        self.ollama_host,
                        self.model,
                    )

                    continue

                except (
                    httpx.ConnectError,
                    httpx.ReadError,
                    httpx.ReadTimeout,
                ) as exc:
                    last_error = exc

                    logger.warning(
                        "Ollama transport error | "
                        "attempt=%d/%d "
                        "model=%s "
                        "host=%s "
                        "error=%s",
                        attempt,
                        _LLM_MAX_ATTEMPTS,
                        self.model,
                        self.ollama_host,
                        exc,
                        exc_info=True,
                    )

                    if attempt >= _LLM_MAX_ATTEMPTS:
                        raise

                    self.ollama = self._create_ollama_client()

                    logger.info(
                        "Created fresh Ollama client for retry | "
                        "host=%s "
                        "model=%s",
                        self.ollama_host,
                        self.model,
                    )

                    continue

                except Exception:
                    # Do not hide application/programming errors behind
                    # the transport retry mechanism.
                    raise

            # This should never normally be reached because the final
            # attempt raises its exception.
            if last_error is not None:
                raise last_error

            raise RuntimeError(
                "Ollama generation failed without an exception"
            )

    # =================================================================
    # RETRIEVE CONTEXT
    # =================================================================

    async def retrieve_context(
        self,
        *,
        question: str,
        tenant_id: UUID,
        knowledge_base_id: UUID,
        retrieval_k: int = 20,
        final_k: int = 5,
    ) -> RAGContext:
        """
        Execute retrieval, reranking, relevance filtering,
        confidence evaluation, and context building.

        No LLM call is made here.

        Timing instrumentation is intentionally kept here so we can
        identify the expensive stage without changing pipeline behavior.
        """

        total_start = perf_counter()

        # =============================================================
        # 1. Validate input
        # =============================================================

        validation_start = perf_counter()

        question = question.strip()

        if not question:
            raise ValueError("Question cannot be empty")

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

        validation_time = perf_counter() - validation_start

        # =============================================================
        # 2. Vector retrieval
        # =============================================================

        retrieval_start = perf_counter()

        chunks = await self.retriever.retrieve(
            query=question,
            tenant_id=tenant_id,
            knowledge_base_id=knowledge_base_id,
            retrieval_k=retrieval_k,
        )

        retrieval_time = perf_counter() - retrieval_start

        if not chunks:
            total_time = perf_counter() - total_start

            logger.info(
                "RAG timing | "
                "retrieval=%.3fs "
                "total=%.3fs "
                "candidates=0",
                retrieval_time,
                total_time,
            )

            raise ValueError(
                "No candidate context found"
            )

        # =============================================================
        # 3. Cross-Encoder reranking
        # =============================================================

        reranking_start = perf_counter()

        reranked_chunks = self.reranker.rerank(
            query=question,
            chunks=chunks,
        )

        reranking_time = perf_counter() - reranking_start

        if not reranked_chunks:
            total_time = perf_counter() - total_start

            logger.info(
                "RAG timing | "
                "retrieval=%.3fs "
                "reranking=%.3fs "
                "total=%.3fs "
                "candidates=%d "
                "reranked=0",
                retrieval_time,
                reranking_time,
                total_time,
                len(chunks),
            )

            raise ValueError(
                "No chunks available after reranking"
            )

        # =============================================================
        # 4. Relevance filtering
        # =============================================================

        relevance_start = perf_counter()

        relevance: RelevanceDecision = (
            self.relevance_policy.filter(
                reranked_chunks
            )
        )

        relevance_time = perf_counter() - relevance_start

        # =============================================================
        # 5. Confidence evaluation
        # =============================================================

        confidence_start = perf_counter()

        confidence = self.confidence_evaluator.evaluate(
            relevance
        )

        confidence_time = perf_counter() - confidence_start

        # =============================================================
        # 6. No-answer condition
        # =============================================================

        if not confidence.can_answer:
            total_time = perf_counter() - total_start

            logger.info(
                "RAG timing | "
                "validation=%.3fs "
                "retrieval=%.3fs "
                "reranking=%.3fs "
                "relevance=%.3fs "
                "confidence=%.3fs "
                "total=%.3fs "
                "candidates=%d "
                "accepted=%d "
                "can_answer=false",
                validation_time,
                retrieval_time,
                reranking_time,
                relevance_time,
                confidence_time,
                total_time,
                len(chunks),
                len(relevance.accepted),
            )

            return self._build_rag_context(
                question=question,
                chunks=[],
                context="",
                relevance=relevance,
                confidence=confidence,
            )

        # =============================================================
        # 7. Select final chunks
        # =============================================================

        selection_start = perf_counter()

        final_chunks = relevance.accepted[:final_k]

        selection_time = perf_counter() - selection_start

        if not final_chunks:
            total_time = perf_counter() - total_start

            logger.info(
                "RAG timing | "
                "validation=%.3fs "
                "retrieval=%.3fs "
                "reranking=%.3fs "
                "relevance=%.3fs "
                "confidence=%.3fs "
                "selection=%.3fs "
                "total=%.3fs "
                "candidates=%d "
                "accepted=0",
                validation_time,
                retrieval_time,
                reranking_time,
                relevance_time,
                confidence_time,
                selection_time,
                total_time,
                len(chunks),
            )

            return self._build_rag_context(
                question=question,
                chunks=[],
                context="",
                relevance=relevance,
                confidence=confidence,
            )

        # =============================================================
        # 8. Context management
        # =============================================================

        context_start = perf_counter()

        context_result = self.context_manager.build(
            final_chunks
        )

        context_time = perf_counter() - context_start

        if not context_result.chunks:
            total_time = perf_counter() - total_start

            logger.info(
                "RAG timing | "
                "validation=%.3fs "
                "retrieval=%.3fs "
                "reranking=%.3fs "
                "relevance=%.3fs "
                "confidence=%.3fs "
                "selection=%.3fs "
                "context=%.3fs "
                "total=%.3fs "
                "candidates=%d "
                "accepted=%d "
                "final=0",
                validation_time,
                retrieval_time,
                reranking_time,
                relevance_time,
                confidence_time,
                selection_time,
                context_time,
                total_time,
                len(chunks),
                len(relevance.accepted),
            )

            return self._build_rag_context(
                question=question,
                chunks=[],
                context="",
                relevance=relevance,
                confidence=confidence,
            )

        # =============================================================
        # 9. Return retrieval context
        # =============================================================

        total_time = perf_counter() - total_start

        logger.info(
            "RAG timing | "
            "validation=%.3fs "
            "retrieval=%.3fs "
            "reranking=%.3fs "
            "relevance=%.3fs "
            "confidence=%.3fs "
            "selection=%.3fs "
            "context=%.3fs "
            "total=%.3fs "
            "candidates=%d "
            "accepted=%d "
            "final=%d "
            "can_answer=true",
            validation_time,
            retrieval_time,
            reranking_time,
            relevance_time,
            confidence_time,
            selection_time,
            context_time,
            total_time,
            len(chunks),
            len(relevance.accepted),
            len(context_result.chunks),
        )

        return self._build_rag_context(
            question=question,
            chunks=context_result.chunks,
            context=context_result.context,
            relevance=relevance,
            confidence=confidence,
        )

    # =================================================================
    # ANSWER
    # =================================================================

    async def answer(
        self,
        *,
        question: str,
        tenant_id: UUID,
        knowledge_base_id: UUID,
        retrieval_k: int = 20,
        final_k: int = 5,
    ) -> RAGResult:
        """
        Execute the complete RAG pipeline including LLM generation.
        """

        total_start = perf_counter()

        # =============================================================
        # 1. Retrieval / context
        # =============================================================

        rag_start = perf_counter()

        rag_context = await self.retrieve_context(
            question=question,
            tenant_id=tenant_id,
            knowledge_base_id=knowledge_base_id,
            retrieval_k=retrieval_k,
            final_k=final_k,
        )

        rag_time = perf_counter() - rag_start

        # =============================================================
        # 2. No-answer
        # =============================================================

        if (
            not rag_context.confidence.can_answer
            or not rag_context.context
            or not rag_context.chunks
        ):
            total_time = perf_counter() - total_start

            logger.info(
                "RAG timing | "
                "context=%.3fs "
                "llm=0.000s "
                "total=%.3fs "
                "model=%s "
                "answer_generated=false",
                rag_time,
                total_time,
                self.model,
            )

            return RAGResult(
                question=rag_context.question,
                answer=self.NO_ANSWER_MESSAGE,
                chunks=[],
                confidence=rag_context.confidence,
            )

        # =============================================================
        # 3. Build prompt
        # =============================================================

        prompt_start = perf_counter()

        prompt = self._build_prompt(
            question=rag_context.question,
            context=rag_context.context,
        )

        prompt_time = perf_counter() - prompt_start

        # =============================================================
        # 4. Generate answer
        # =============================================================

        llm_start = perf_counter()

        logger.info(
            ">>> RAG LLM START | "
            "model=%s "
            "chunks=%d "
            "question_chars=%d "
            "context_chars=%d",
            self.model,
            len(rag_context.chunks),
            len(rag_context.question),
            len(rag_context.context),
        )

        response = await self._generate_with_ollama(
            system=prompt["system"],
            user=prompt["user"],
        )

        llm_time = perf_counter() - llm_start

        logger.info(
            ">>> RAG LLM END | "
            "model=%s "
            "duration=%.3fs",
            self.model,
            llm_time,
        )

        # =============================================================
        # 5. Extract answer
        # =============================================================

        extraction_start = perf_counter()

        answer = self._extract_ollama_answer(
            response
        )

        extraction_time = perf_counter() - extraction_start

        logger.info(
            ">>> RAG ANSWER END | "
            "answer_chars=%d",
            len(answer),
        )

        # =============================================================
        # 6. Total timing
        # =============================================================

        total_time = perf_counter() - total_start

        logger.info(
            "RAG timing | "
            "context=%.3fs "
            "prompt=%.3fs "
            "llm=%.3fs "
            "extraction=%.3fs "
            "total=%.3fs "
            "model=%s "
            "chunks=%d "
            "question_chars=%d "
            "context_chars=%d "
            "answer_chars=%d "
            "answer_generated=true",
            rag_time,
            prompt_time,
            llm_time,
            extraction_time,
            total_time,
            self.model,
            len(rag_context.chunks),
            len(rag_context.question),
            len(rag_context.context),
            len(answer),
        )

        # =============================================================
        # 7. Return result
        # =============================================================

        return RAGResult(
            question=rag_context.question,
            answer=answer,
            chunks=rag_context.chunks,
            confidence=rag_context.confidence,
        )

    # =================================================================
    # OLLAMA RESPONSE
    # =================================================================

    @staticmethod
    def _extract_ollama_answer(
        response: object,
    ) -> str:
        """
        Extract generated text from an Ollama response.

        Supports:

        1. Current typed Ollama ChatResponse.
        2. Dictionary-based responses used by tests/mocks.
        """

        # =============================================================
        # 1. Typed Ollama response
        # =============================================================

        message = getattr(
            response,
            "message",
            None,
        )

        if message is not None:
            content = getattr(
                message,
                "content",
                None,
            )

            if isinstance(content, str):
                answer = content.strip()

                if answer:
                    return answer

        # =============================================================
        # 2. Dictionary response
        # =============================================================

        if isinstance(response, dict):
            message_data = response.get(
                "message"
            )

            if isinstance(message_data, dict):
                content = message_data.get(
                    "content"
                )

                if isinstance(content, str):
                    answer = content.strip()

                    if answer:
                        return answer

        # =============================================================
        # 3. Invalid response
        # =============================================================

        raise RuntimeError(
            "Invalid Ollama response: "
            "missing message content"
        )

    # =================================================================
    # INTERNAL HELPERS
    # =================================================================

    @staticmethod
    def _build_rag_context(
        *,
        question: str,
        chunks: list[RetrievedChunk],
        context: str,
        relevance: RelevanceDecision,
        confidence: ConfidenceResult,
    ) -> RAGContext:
        """
        Construct a RAGContext consistently.
        """

        return RAGContext(
            question=question,
            chunks=chunks,
            context=context,
            best_rerank_score=relevance.best_score,
            score_gap=relevance.score_gap,
            relevance_threshold=relevance.threshold,
            confidence=confidence,
        )

    def _build_prompt(
        self,
        *,
        question: str,
        context: str,
    ) -> dict[str, str]:
        """
        Build the final prompt sent to Ollama.
        """

        return self.prompt_builder.build(
            question=question,
            context=context,
        )
        