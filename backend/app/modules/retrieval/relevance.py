
from dataclasses import dataclass

from app.modules.retrieval.service import RetrievedChunk


@dataclass(frozen=True)
class RelevanceDecision:
    """
    Result of the relevance filtering stage.

    accepted:
        Chunks considered relevant enough for the final context.

    rejected:
        Chunks removed from the final context.

    threshold:
        Dynamically calculated minimum reranker score.

    best_score:
        Highest reranker score.

    score_gap:
        Difference between the best and second-best score.

    confidence:
        Separation indicator.

        This is NOT a probability.
    """

    accepted: list[RetrievedChunk]
    rejected: list[RetrievedChunk]

    threshold: float
    best_score: float
    score_gap: float

    confidence: float


class RelevancePolicy:
    """
    Adaptive relevance filtering for reranked chunks.

    Important:

    Cross-Encoder scores are NOT probabilities and are NOT
    constrained to the [0, 1] range.

    They may legitimately be positive or negative, for example:

        3.2
        1.4
        0.2
        -1.0
        -5.8
        -10.0

    Therefore relevance must not depend on a hard
    ``minimum_score=0`` assumption.

    The policy combines:

        1. absolute score separation from the best result
        2. score gap between the first and second result
        3. minimum score as a soft floor
        4. maximum number of accepted chunks

    This class does NOT retrieve or rerank chunks.
    """

    def __init__(
        self,
        *,
        minimum_score: float = -4.0,
        max_chunks: int = 5,
        absolute_margin: float = 1.5,
        relative_margin: float = 0.35,
        gap_multiplier: float = 0.50,
        minimum_confidence: float = 0.0,
    ) -> None:
        if max_chunks <= 0:
            raise ValueError("max_chunks must be greater than zero")

        if absolute_margin < 0:
            raise ValueError("absolute_margin cannot be negative")

        if not 0 <= relative_margin <= 1:
            raise ValueError("relative_margin must be between 0 and 1")

        if not 0 <= gap_multiplier <= 1:
            raise ValueError("gap_multiplier must be between 0 and 1")

        if not 0 <= minimum_confidence <= 1:
            raise ValueError("minimum_confidence must be between 0 and 1")

        self.minimum_score = minimum_score
        self.max_chunks = max_chunks
        self.absolute_margin = absolute_margin
        self.relative_margin = relative_margin
        self.gap_multiplier = gap_multiplier
        self.minimum_confidence = minimum_confidence

    def filter(
        self,
        chunks: list[RetrievedChunk],
    ) -> RelevanceDecision:
        """
        Filter reranked chunks using an adaptive threshold.

        The policy is intentionally independent of whether the
        Cross-Encoder produces positive or negative scores.
        """

        if not chunks:
            return RelevanceDecision(
                accepted=[],
                rejected=[],
                threshold=self.minimum_score,
                best_score=0.0,
                score_gap=0.0,
                confidence=0.0,
            )

        # =========================================================
        # 1. Separate scored / unscored chunks
        # =========================================================

        scored_chunks = [
            chunk
            for chunk in chunks
            if chunk.reranker_score is not None
        ]

        unscored_chunks = [
            chunk
            for chunk in chunks
            if chunk.reranker_score is None
        ]

        if not scored_chunks:
            return RelevanceDecision(
                accepted=[],
                rejected=list(chunks),
                threshold=self.minimum_score,
                best_score=0.0,
                score_gap=0.0,
                confidence=0.0,
            )

        # =========================================================
        # 2. Sort by reranker score
        # =========================================================

        scored_chunks.sort(
            key=lambda chunk: float(chunk.reranker_score),
            reverse=True,
        )

        scores = [
            float(chunk.reranker_score)
            for chunk in scored_chunks
        ]

        best_score = scores[0]

        second_score = (
            scores[1]
            if len(scores) > 1
            else best_score
        )

        # =========================================================
        # 3. Score gap
        # =========================================================

        score_gap = max(
            0.0,
            best_score - second_score,
        )

        # =========================================================
        # 4. Confidence / separation
        # =========================================================

        if len(scores) == 1:
            confidence = 1.0
        else:
            score_range = max(
                best_score - scores[-1],
                1e-6,
            )

            confidence = min(
                1.0,
                score_gap / score_range,
            )

        # =========================================================
        # 5. Absolute threshold
        #
        # Example:
        #
        # best = 1.827
        # margin = 1.5
        #
        # threshold = 0.327
        #
        # Example with negative scores:
        #
        # best = -1.026
        # margin = 1.5
        #
        # threshold = -2.526
        #
        # Negative thresholds are completely valid.
        # =========================================================

        absolute_threshold = (
            best_score - self.absolute_margin
        )

        # =========================================================
        # 6. Gap-based threshold
        #
        # If the first result is significantly better than the
        # second result, retain chunks close to the best result.
        #
        # Example:
        #
        # best   = -1.026
        # second = -8.386
        # gap    = 7.360
        #
        # gap threshold:
        #
        # -1.026 - (7.360 * 0.50)
        # = -4.706
        #
        # This correctly accepts the strong top result even
        # though its Cross-Encoder score is negative.
        # =========================================================

        gap_threshold = (
            best_score
            - (score_gap * self.gap_multiplier)
        )

        # =========================================================
        # 7. Base adaptive threshold
        #
        # We use the stricter of:
        #
        #   - absolute separation
        #   - gap separation
        #
        # Both thresholds are always <= best_score.
        # =========================================================

        threshold = max(
            absolute_threshold,
            gap_threshold,
        )

        # =========================================================
        # 8. Minimum score as a soft floor
        #
        # Do NOT allow minimum_score to make the best result
        # impossible to accept.
        #
        # If best_score itself is above minimum_score, the floor
        # can be applied normally.
        #
        # If best_score is below minimum_score, a strong score
        # gap can still justify accepting the best result.
        # =========================================================

        if best_score >= self.minimum_score:
            threshold = max(
                threshold,
                self.minimum_score,
            )

        # =========================================================
        # 9. Confidence gate
        # =========================================================

        if confidence < self.minimum_confidence:
            threshold = best_score

        # =========================================================
        # 10. Safety clamp
        #
        # A threshold above best_score would make every scored
        # chunk fail.
        #
        # That must never happen merely because of score scaling.
        # =========================================================

        threshold = min(
            threshold,
            best_score,
        )

        # =========================================================
        # 11. Select accepted chunks
        # =========================================================

        accepted: list[RetrievedChunk] = []
        rejected: list[RetrievedChunk] = []

        for chunk in scored_chunks:
            score = float(chunk.reranker_score)

            if (
                score >= threshold
                and len(accepted) < self.max_chunks
            ):
                accepted.append(chunk)
            else:
                rejected.append(chunk)

        # =========================================================
        # 12. Unscored chunks are always rejected
        # =========================================================

        rejected.extend(unscored_chunks)

        return RelevanceDecision(
            accepted=accepted,
            rejected=rejected,
            threshold=threshold,
            best_score=best_score,
            score_gap=score_gap,
            confidence=confidence,
        )

