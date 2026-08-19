from dataclasses import dataclass

from app.modules.retrieval.service import RetrievedChunk


@dataclass(frozen=True)
class ContextBuildResult:
    """
    Final context prepared for the LLM.
    """

    chunks: list[RetrievedChunk]

    context: str

    token_estimate: int


class ContextManager:
    """
    Builds the final context for the LLM.

    Responsibilities:

        Relevant chunks
              ↓
        Deduplication
              ↓
        Maximum chunk limit
              ↓
        Context size control
              ↓
        Final context
    """

    def __init__(
        self,
        *,
        max_chunks: int = 5,
        max_characters: int = 12000,
    ) -> None:
        if max_chunks <= 0:
            raise ValueError("max_chunks must be greater than zero")

        if max_characters <= 0:
            raise ValueError("max_characters must be greater than zero")

        self.max_chunks = max_chunks
        self.max_characters = max_characters

    def build(
        self,
        chunks: list[RetrievedChunk],
    ) -> ContextBuildResult:
        """
        Build final context from already filtered chunks.

        The chunks are expected to be ordered by relevance.
        """

        if not chunks:
            return ContextBuildResult(
                chunks=[],
                context="",
                token_estimate=0,
            )

        # =========================================================
        # 1. Deduplicate
        # =========================================================

        unique_chunks = self._deduplicate(chunks)

        # =========================================================
        # 2. Respect max chunks
        # =========================================================

        unique_chunks = unique_chunks[: self.max_chunks]

        # =========================================================
        # 3. Respect character budget
        # =========================================================

        selected: list[RetrievedChunk] = []

        for chunk in unique_chunks:
            if not chunk.text.strip():
                continue

            candidate_chunks = [
                *selected,
                chunk,
            ]

            candidate_context = self._build_context(candidate_chunks)

            if len(candidate_context) > self.max_characters:
                # If no chunk can fit, return empty context.
                if not selected:
                    return ContextBuildResult(
                        chunks=[],
                        context="",
                        token_estimate=0,
                    )

                break

            selected.append(chunk)

        context = self._build_context(selected)

        token_estimate = (
            max(
                1,
                len(context) // 4,
            )
            if context
            else 0
        )

        return ContextBuildResult(
            chunks=selected,
            context=context,
            token_estimate=token_estimate,
        )

    @staticmethod
    def _deduplicate(
        chunks: list[RetrievedChunk],
    ) -> list[RetrievedChunk]:
        """
        Remove duplicate document/chunk combinations.

        Highest-ranked occurrence is preserved because
        input chunks are already ordered.
        """

        seen: set[tuple] = set()

        result: list[RetrievedChunk] = []

        for chunk in chunks:
            key = (
                chunk.document_id,
                chunk.chunk_index,
            )

            if key in seen:
                continue

            seen.add(key)
            result.append(chunk)

        return result

    @staticmethod
    def _format_chunk(
        *,
        index: int,
        chunk: RetrievedChunk,
    ) -> str:
        """
        Format one source for the LLM.
        """

        reranker_score = "N/A" if chunk.reranker_score is None else f"{chunk.reranker_score:.4f}"

        return (
            f"[Source {index}]\n"
            f"Document ID: {chunk.document_id}\n"
            f"Chunk: {chunk.chunk_index}\n"
            f"Retrieval Score: "
            f"{chunk.retrieval_score:.4f}\n"
            f"Reranker Score: "
            f"{reranker_score}\n"
            f"Content:\n"
            f"{chunk.text.strip()}"
        )

    @classmethod
    def _build_context(
        cls,
        chunks: list[RetrievedChunk],
    ) -> str:
        """
        Build the final context string.
        """

        return "\n\n".join(
            cls._format_chunk(
                index=index,
                chunk=chunk,
            )
            for index, chunk in enumerate(
                chunks,
                start=1,
            )
        )
