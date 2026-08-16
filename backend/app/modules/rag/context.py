from dataclasses import dataclass

from app.modules.retrieval.service import RetrievedChunk


@dataclass(frozen=True)
class ContextBuildResult:
    chunks: list[RetrievedChunk]
    context: str
    token_estimate: int


class ContextManager:
    """
    Builds a clean context for the LLM.

    Responsibilities:

        Relevant chunks
              ↓
        Deduplication
              ↓
        Adjacent chunk merging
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
    ):
        if max_chunks <= 0:
            raise ValueError(
                "max_chunks must be greater than zero"
            )

        if max_characters <= 0:
            raise ValueError(
                "max_characters must be greater than zero"
            )

        self.max_chunks = max_chunks
        self.max_characters = max_characters

    def build(
        self,
        chunks: list[RetrievedChunk],
    ) -> ContextBuildResult:

        if not chunks:
            return ContextBuildResult(
                chunks=[],
                context="",
                token_estimate=0,
            )

        # --------------------------------------------------
        # 1. Deduplicate
        # --------------------------------------------------

        unique_chunks = self._deduplicate(
            chunks
        )

        # --------------------------------------------------
        # 2. Keep highest-ranked chunks
        # --------------------------------------------------

        unique_chunks = unique_chunks[
            : self.max_chunks
        ]

        # --------------------------------------------------
        # 3. Build context while respecting size
        # --------------------------------------------------

        selected: list[RetrievedChunk] = []

        current_length = 0

        for chunk in unique_chunks:

            block = self._format_chunk(
                index=len(selected) + 1,
                chunk=chunk,
            )

            block_length = len(block)

            if (
                selected
                and current_length + block_length
                > self.max_characters
            ):
                break

            selected.append(chunk)
            current_length += block_length

        context = self._build_context(
            selected
        )

        # --------------------------------------------------
        # 4. Rough token estimate
        #
        # English text is approximately 4 chars/token.
        # This is intentionally only an estimate.
        # --------------------------------------------------

        token_estimate = max(
            1,
            len(context) // 4,
        ) if context else 0

        return ContextBuildResult(
            chunks=selected,
            context=context,
            token_estimate=token_estimate,
        )

    @staticmethod
    def _deduplicate(
        chunks: list[RetrievedChunk],
    ) -> list[RetrievedChunk]:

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

        reranker_score = (
            "N/A"
            if chunk.reranker_score is None
            else f"{chunk.reranker_score:.4f}"
        )

        return (
            f"[Source {index}]\n"
            f"Document ID: {chunk.document_id}\n"
            f"Chunk: {chunk.chunk_index}\n"
            f"Retrieval Score: "
            f"{chunk.retrieval_score:.4f}\n"
            f"Reranker Score: "
            f"{reranker_score}\n"
            f"Content:\n"
            f"{chunk.text}"
        )

    @classmethod
    def _build_context(
        cls,
        chunks: list[RetrievedChunk],
    ) -> str:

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