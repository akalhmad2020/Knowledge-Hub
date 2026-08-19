from dataclasses import dataclass
from enum import StrEnum

from app.modules.retrieval.relevance import (
    RelevanceDecision,
)


class ConfidenceLevel(StrEnum):
    """
    Application-level classification of evidence quality.

    This is NOT a probability.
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
        to send context to the LLM.
        """

        return self.level in {
            ConfidenceLevel.HIGH,
            ConfidenceLevel.MEDIUM,
        }


class ConfidenceEvaluator:
    """
    Evaluates the quality of retrieved evidence.

    This class does NOT evaluate the generated LLM answer.

    It evaluates retrieval/reranking evidence using:

        1. Best reranker score
        2. Score gap
        3. Number of accepted chunks
    """

    def __init__(
        self,
        *,
        high_score: float = 3.0,
        medium_score: float = 1.5,
        high_gap: float = 1.5,
        medium_gap: float = 0.5,
    ) -> None:
        if medium_score > high_score:
            raise ValueError("medium_score cannot be greater than high_score")

        if medium_gap > high_gap:
            raise ValueError("medium_gap cannot be greater than high_gap")

        self.high_score = high_score
        self.medium_score = medium_score
        self.high_gap = high_gap
        self.medium_gap = medium_gap

    def evaluate(
        self,
        decision: RelevanceDecision,
    ) -> ConfidenceResult:
        """
        Evaluate the evidence represented by a
        RelevanceDecision.
        """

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
        chunk_count = len(chunks)

        # =========================================================
        # HIGH confidence
        # =========================================================

        if best_score >= self.high_score and (score_gap >= self.high_gap or chunk_count >= 2):
            return ConfidenceResult(
                level=ConfidenceLevel.HIGH,
                score=1.0,
                best_score=best_score,
                score_gap=score_gap,
                chunk_count=chunk_count,
            )

        # =========================================================
        # MEDIUM confidence
        # =========================================================

        if best_score >= self.medium_score and (score_gap >= self.medium_gap or chunk_count >= 2):
            return ConfidenceResult(
                level=ConfidenceLevel.MEDIUM,
                score=0.7,
                best_score=best_score,
                score_gap=score_gap,
                chunk_count=chunk_count,
            )

        # =========================================================
        # LOW confidence
        # =========================================================

        return ConfidenceResult(
            level=ConfidenceLevel.LOW,
            score=0.3,
            best_score=best_score,
            score_gap=score_gap,
            chunk_count=chunk_count,
        )
