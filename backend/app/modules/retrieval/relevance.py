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
        Simple normalized confidence indicator based on
        the relationship between the best result and the
        remaining candidates.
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

    The policy does NOT retrieve documents and does NOT
    perform reranking.

    Responsibilities:

        Reranked chunks
              ↓
        Score analysis
              ↓
        Dynamic threshold
              ↓
        Relevant chunks
    """

    def __init__(
        self,
        *,
        minimum_score: float = 0.0,
        max_chunks: int = 5,
        absolute_margin: float = 1.5,
        relative_margin: float = 0.35,
        gap_multiplier: float = 0.50,
        minimum_confidence: float = 0.0,
    ):
        if max_chunks <= 0:
            raise ValueError(
                "max_chunks must be greater than zero"
            )

        if absolute_margin < 0:
            raise ValueError(
                "absolute_margin cannot be negative"
            )

        if not 0 <= relative_margin <= 1:
            raise ValueError(
                "relative_margin must be between 0 and 1"
            )

        if not 0 <= gap_multiplier <= 1:
            raise ValueError(
                "gap_multiplier must be between 0 and 1"
            )

        if not 0 <= minimum_confidence <= 1:
            raise ValueError(
                "minimum_confidence must be between 0 and 1"
            )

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

        if not chunks:
            return RelevanceDecision(
                accepted=[],
                rejected=[],
                threshold=self.minimum_score,
                best_score=0.0,
                score_gap=0.0,
                confidence=0.0,
            )

        # --------------------------------------------------
        # 1. Sort by reranker score
        # --------------------------------------------------

        ranked_chunks = sorted(
            chunks,
            key=lambda chunk: (
                chunk.reranker_score
                if chunk.reranker_score is not None
                else float("-inf")
            ),
            reverse=True,
        )

        # --------------------------------------------------
        # Remove chunks without reranker score
        # --------------------------------------------------

        scored_chunks = [
            chunk
            for chunk in ranked_chunks
            if chunk.reranker_score is not None
        ]

        unscored_chunks = [
            chunk
            for chunk in ranked_chunks
            if chunk.reranker_score is None
        ]

        if not scored_chunks:
            return RelevanceDecision(
                accepted=[],
                rejected=ranked_chunks,
                threshold=self.minimum_score,
                best_score=0.0,
                score_gap=0.0,
                confidence=0.0,
            )

        # --------------------------------------------------
        # 2. Extract scores
        # --------------------------------------------------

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

        # --------------------------------------------------
        # 3. Calculate score gap
        # --------------------------------------------------

        score_gap = max(
            0.0,
            best_score - second_score,
        )

        # --------------------------------------------------
        # 4. Calculate confidence
        #
        # The confidence represents how clearly the best
        # candidate separates itself from the rest.
        #
        # It is intentionally NOT treated as a probability.
        # --------------------------------------------------

        if len(scores) == 1:
            confidence = 1.0

        else:
            score_range = max(
                scores[0] - scores[-1],
                1e-6,
            )

            confidence = min(
                1.0,
                score_gap / score_range,
            )

        # --------------------------------------------------
        # 5. Calculate adaptive threshold
        #
        # We combine three signals:
        #
        # A. Minimum allowed score
        #
        # B. Absolute distance from best score
        #
        # C. Relative distance from best score
        #
        # This avoids depending on one fixed threshold.
        # --------------------------------------------------

        absolute_threshold = (
            best_score
            - self.absolute_margin
        )

        relative_threshold = (
            best_score
            * (1.0 - self.relative_margin)
        )

        adaptive_threshold = max(
            self.minimum_score,
            absolute_threshold,
            relative_threshold,
        )

        # --------------------------------------------------
        # 6. Use score gap when there is a strong separation
        # --------------------------------------------------

        if score_gap > 0:
            gap_threshold = (
                best_score
                - (
                    score_gap
                    * self.gap_multiplier
                )
            )

            adaptive_threshold = max(
                adaptive_threshold,
                gap_threshold,
            )

        # --------------------------------------------------
        # 7. Apply confidence gate
        # --------------------------------------------------

        if confidence < self.minimum_confidence:
            adaptive_threshold = max(
                adaptive_threshold,
                best_score,
            )

        # --------------------------------------------------
        # 8. Select accepted chunks
        # --------------------------------------------------

        accepted: list[RetrievedChunk] = []
        rejected: list[RetrievedChunk] = []

        for chunk in scored_chunks:

            score = float(
                chunk.reranker_score
            )

            if (
                score >= adaptive_threshold
                and len(accepted) < self.max_chunks
            ):
                accepted.append(chunk)

            else:
                rejected.append(chunk)

        # --------------------------------------------------
        # 9. Unscored chunks are always rejected
        # --------------------------------------------------

        rejected.extend(
            unscored_chunks
        )

        return RelevanceDecision(
            accepted=accepted,
            rejected=rejected,
            threshold=adaptive_threshold,
            best_score=best_score,
            score_gap=score_gap,
            confidence=confidence,
        )