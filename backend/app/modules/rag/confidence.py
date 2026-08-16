from dataclasses import dataclass
from enum import StrEnum

from app.modules.retrieval.relevance import (
    RelevanceDecision,
)


class ConfidenceLevel(StrEnum):
    """
    Confidence level of the retrieved evidence.

    This is NOT a probability.
    It is an application-level classification.
    """

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NONE = "none"


@dataclass(frozen=True)
class ConfidenceResult:
    """
    Result of evidence confidence evaluation.
    """

    level: ConfidenceLevel
    score: float
    best_score: float
    score_gap: float
    chunk_count: int

    @property
    def can_answer(self) -> bool:
        """
        Determines whether enough evidence exists
        to send the context to the LLM.
        """

        return self.level in {
            ConfidenceLevel.HIGH,
            ConfidenceLevel.MEDIUM,
        }


class ConfidenceEvaluator:
    """
    Evaluates the quality of retrieved evidence.

    Important:

    This class does NOT evaluate the quality of the
    generated LLM answer.

    It only evaluates the retrieval/reranking evidence.

    Signals:

        1. Number of accepted chunks
        2. Best reranker score
        3. Gap between first and second result
    """

    def __init__(
        self,
        *,
        high_score: float = 3.0,
        medium_score: float = 1.5,
        high_gap: float = 1.5,
        medium_gap: float = 0.5,
    ):
        self.high_score = high_score
        self.medium_score = medium_score

        self.high_gap = high_gap
        self.medium_gap = medium_gap

    def evaluate(
        self,
        decision: RelevanceDecision,
    ) -> ConfidenceResult:

        chunks = decision.accepted

        if not chunks:
            return ConfidenceResult(
                level=ConfidenceLevel.NONE,
                score=0.0,
                best_score=decision.best_score,
                score_gap=decision.score_gap,
                chunk_count=0,
            )

        best_score = decision.best_score
        score_gap = decision.score_gap

        # --------------------------------------------------
        # Strong evidence
        # --------------------------------------------------

        if (
            best_score >= self.high_score
            and (
                score_gap >= self.high_gap
                or len(chunks) >= 2
            )
        ):
            return ConfidenceResult(
                level=ConfidenceLevel.HIGH,
                score=1.0,
                best_score=best_score,
                score_gap=score_gap,
                chunk_count=len(chunks),
            )

        # --------------------------------------------------
        # Moderate evidence
        # --------------------------------------------------

        if (
            best_score >= self.medium_score
            and (
                score_gap >= self.medium_gap
                or len(chunks) >= 2
            )
        ):
            return ConfidenceResult(
                level=ConfidenceLevel.MEDIUM,
                score=0.7,
                best_score=best_score,
                score_gap=score_gap,
                chunk_count=len(chunks),
            )

        # --------------------------------------------------
        # Weak evidence
        # --------------------------------------------------

        return ConfidenceResult(
            level=ConfidenceLevel.LOW,
            score=0.3,
            best_score=best_score,
            score_gap=score_gap,
            chunk_count=len(chunks),
        )