import re
from dataclasses import dataclass


@dataclass
class TextChunk:
    text: str
    chunk_index: int


class TextChunker:
    def __init__(
        self,
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
    ):
        if chunk_size <= 0:
            raise ValueError(
                "chunk_size must be greater than 0"
            )

        if chunk_overlap < 0:
            raise ValueError(
                "chunk_overlap cannot be negative"
            )

        if chunk_overlap >= chunk_size:
            raise ValueError(
                "chunk_overlap must be smaller than chunk_size"
            )

        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

        # New content that can be added to a chunk
        # after accounting for the overlap.
        self.content_size = (
            chunk_size - chunk_overlap
        )

    def chunk_text(
        self,
        text: str,
    ) -> list[TextChunk]:

        if not text or not text.strip():
            return []

        text = self._normalize_text(text)

        paragraphs = self._split_into_paragraphs(text)

        chunks: list[str] = []

        current_chunk = ""

        for paragraph in paragraphs:

            # A paragraph that fits into the current chunk.
            candidate = self._join_text(
                current_chunk,
                paragraph,
            )

            if len(candidate) <= self.content_size:
                current_chunk = candidate
                continue

            # Flush current chunk.
            if current_chunk:
                chunks.append(current_chunk)
                current_chunk = ""

            # Paragraph itself fits into the content budget.
            if len(paragraph) <= self.content_size:
                current_chunk = paragraph
                continue

            # Paragraph is too large.
            paragraph_chunks = self._split_long_paragraph(
                paragraph
            )

            chunks.extend(paragraph_chunks)

        if current_chunk:
            chunks.append(current_chunk)

        return self._build_chunks_with_overlap(chunks)

    def _normalize_text(
        self,
        text: str,
    ) -> str:

        # Normalize line endings.
        text = text.replace("\r\n", "\n")
        text = text.replace("\r", "\n")

        # Remove HTML space entity produced
        # by some PDF extraction pipelines.
        text = text.replace("&#x20;", " ")

        # Normalize whitespace inside lines.
        text = re.sub(
            r"[ \t]+",
            " ",
            text,
        )

        # Remove spaces around newlines.
        text = re.sub(
            r" *\n *",
            "\n",
            text,
        )

        # Normalize excessive blank lines.
        text = re.sub(
            r"\n{3,}",
            "\n\n",
            text,
        )

        return text.strip()

    def _split_into_paragraphs(
        self,
        text: str,
    ) -> list[str]:

        paragraphs = re.split(
            r"\n\s*\n",
            text,
        )

        return [
            paragraph.strip()
            for paragraph in paragraphs
            if paragraph.strip()
        ]

    def _split_long_paragraph(
        self,
        paragraph: str,
    ) -> list[str]:

        sentences = re.split(
            r"(?<=[.!?])\s+",
            paragraph,
        )

        chunks: list[str] = []

        current = ""

        for sentence in sentences:

            sentence = sentence.strip()

            if not sentence:
                continue

            candidate = self._join_text(
                current,
                sentence,
            )

            if len(candidate) <= self.content_size:
                current = candidate
                continue

            if current:
                chunks.append(current)
                current = ""

            if len(sentence) <= self.content_size:
                current = sentence
                continue

            sentence_chunks = self._split_by_words(
                sentence
            )

            chunks.extend(sentence_chunks)

        if current:
            chunks.append(current)

        return chunks

    def _split_by_words(
        self,
        text: str,
    ) -> list[str]:

        words = text.split()

        chunks: list[str] = []

        current = ""

        for word in words:

            candidate = self._join_text(
                current,
                word,
            )

            if len(candidate) <= self.content_size:
                current = candidate
                continue

            if current:
                chunks.append(current)

            current = word

        if current:
            chunks.append(current)

        return chunks

    def _join_text(
        self,
        first: str,
        second: str,
    ) -> str:

        if not first:
            return second

        if not second:
            return first

        return f"{first} {second}"

    def _get_overlap_text(
        self,
        text: str,
    ) -> str:

        if self.chunk_overlap == 0:
            return ""

        if len(text) <= self.chunk_overlap:
            return text

        overlap = text[-self.chunk_overlap:]

        # Avoid starting the overlap in the middle
        # of a word.
        first_space = overlap.find(" ")

        if first_space != -1:
            overlap = overlap[first_space + 1:]

        return overlap.strip()

    def _build_chunks_with_overlap(
        self,
        chunks: list[str],
    ) -> list[TextChunk]:

        if not chunks:
            return []

        result: list[TextChunk] = []

        for index, chunk in enumerate(chunks):

            chunk = chunk.strip()

            if not chunk:
                continue

            if index == 0 or self.chunk_overlap == 0:
                final_text = chunk

            else:
                previous_text = chunks[index - 1]

                overlap = self._get_overlap_text(
                    previous_text
                )

                final_text = self._join_text(
                    overlap,
                    chunk,
                )

            # This should normally never be exceeded
            # because the base chunks are limited to
            # chunk_size - chunk_overlap.
            if len(final_text) > self.chunk_size:
                final_text = final_text[:self.chunk_size]

                # Avoid ending in the middle of a word.
                last_space = final_text.rfind(" ")

                if last_space != -1:
                    final_text = final_text[:last_space]

            result.append(
                TextChunk(
                    text=final_text.strip(),
                    chunk_index=len(result),
                )
            )

        return result