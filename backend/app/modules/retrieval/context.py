from dataclasses import dataclass

from app.modules.retrieval.service import RetrievedChunk


@dataclass
class ContextResult:
    """
    Result of the context-building stage.

    context:
        Final text that will be sent to the LLM.

    chunks:
        Chunks that were actually included in the context.
    """

    context: str
    chunks: list[RetrievedChunk]


class ContextBuilder:
    """
    Builds the final LLM context from relevant chunks.

    The expected pipeline is:

        Retrieval
            ↓
        Reranking
            ↓
        Relevance filtering
            ↓
        ContextBuilder
            ↓
        LLM context

    ContextBuilder does NOT:
        - retrieve chunks
        - generate embeddings
        - rerank chunks
        - calculate relevance
    """

    def __init__(
        self,
        *,
        max_chunks: int = 5,
        max_characters: int = 12000,
    ) -> None:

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
    ) -> ContextResult:
        """
        Build context from already filtered/reranked chunks.

        The caller is responsible for relevance filtering.

        Chunks are expected to be ordered according to their
        relevance/reranker score.
        """

        if not chunks:
            return ContextResult(
                context="",
                chunks=[],
            )

        selected_chunks: list[RetrievedChunk] = []
        sections: list[str] = []

        current_length = 0

        for chunk in chunks:

            if len(selected_chunks) >= self.max_chunks:
                break

            text = chunk.text.strip()

            if not text:
                continue

            section = (
                f"[Chunk {chunk.chunk_index}]\n"
                f"{text}"
            )

            section_length = len(section)

            # If adding this chunk exceeds the context budget,
            # stop because chunks are already ranked.
            if (
                current_length + section_length
                > self.max_characters
            ):
                break

            sections.append(section)
            selected_chunks.append(chunk)

            current_length += section_length

        context = "\n\n---\n\n".join(sections)

        return ContextResult(
            context=context,
            chunks=selected_chunks,
        )