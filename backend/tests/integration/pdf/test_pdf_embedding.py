import asyncio
from pathlib import Path

from app.infrastructure.chunking.chunker import TextChunker
from app.infrastructure.embeddings.service import EmbeddingService
from app.infrastructure.pdf.extractor import PDFExtractor

PROJECT_ROOT = Path(__file__).resolve().parents[4]

FILE_PATH = (
    PROJECT_ROOT
    / "storage"
    / "tenants"
    / "a750a086-4e2f-4176-8485-c56281c9a6e0"
    / "knowledge-bases"
    / "91c0400a-06d5-4d40-b9b8-b825d0bfbb7b"
    / "a1709fb2-6276-4952-a279-6ebcc9bf4644.pdf"
)


async def test_pdf_chunk_embedding_pipeline() -> None:
    print("=" * 80)
    print("PDF → CHUNKING → EMBEDDING PIPELINE")
    print("=" * 80)

    # ------------------------------------------------------------------
    # 1. PDF
    # ------------------------------------------------------------------

    assert FILE_PATH.is_file(), (
        f"PDF file not found: {FILE_PATH}"
    )

    print()
    print("PDF path:")
    print(FILE_PATH)

    # ------------------------------------------------------------------
    # 2. PDF Extraction
    # ------------------------------------------------------------------

    extractor = PDFExtractor()

    text = await extractor.extract_text(FILE_PATH)

    print()
    print("=" * 80)
    print("PDF EXTRACTION")
    print("=" * 80)

    print(f"Extracted characters: {len(text)}")

    assert text
    assert len(text) > 0

    print("PDF extraction: PASSED")

    # ------------------------------------------------------------------
    # 3. Text Chunking
    # ------------------------------------------------------------------

    chunker = TextChunker(
        chunk_size=1000,
        chunk_overlap=200,
    )

    chunks = chunker.chunk_text(text)

    print()
    print("=" * 80)
    print("CHUNKING")
    print("=" * 80)

    print(f"Total chunks: {len(chunks)}")

    assert chunks
    assert len(chunks) > 0

    for index, chunk in enumerate(chunks):
        assert chunk.chunk_index == index
        assert chunk.text
        assert chunk.text.strip()
        assert len(chunk.text) <= 1000

    print("Chunking validation: PASSED")

    # ------------------------------------------------------------------
    # 4. Embedding
    # ------------------------------------------------------------------

    print()
    print("=" * 80)
    print("EMBEDDING")
    print("=" * 80)

    embedding_service = EmbeddingService()

    texts = [
        chunk.text
        for chunk in chunks
    ]

    embeddings = embedding_service.create_embeddings(
        texts
    )

    print(f"Total chunks: {len(chunks)}")
    print(f"Total embeddings: {len(embeddings)}")

    # Number of embeddings must match number of chunks.
    assert len(embeddings) == len(chunks)

    # Every embedding must have 384 dimensions
    # for all-MiniLM-L6-v2.
    for index, embedding in enumerate(embeddings):
        assert isinstance(embedding, list)
        assert len(embedding) == 384

        # Ensure embedding contains numerical values.
        assert all(
            isinstance(value, float)
            for value in embedding
        )

        # Because normalize_embeddings=True,
        # the vector should have approximately unit length.
        norm = sum(
            value * value
            for value in embedding
        ) ** 0.5

        assert abs(norm - 1.0) < 1e-5, (
            f"Embedding {index} is not normalized: "
            f"norm={norm}"
        )

    print("Embedding generation: PASSED")

    # ------------------------------------------------------------------
    # 5. Chunk ↔ Embedding relationship
    # ------------------------------------------------------------------

    print()
    print("=" * 80)
    print("CHUNK ↔ EMBEDDING VALIDATION")
    print("=" * 80)

    for index, (chunk, embedding) in enumerate(
        zip(chunks, embeddings, strict=True)
    ):
        assert chunk.chunk_index == index
        assert len(embedding) == 384

    print(
        "Every chunk has exactly one corresponding embedding."
    )

    print("Chunk ↔ embedding mapping: PASSED")

    # ------------------------------------------------------------------
    # Final result
    # ------------------------------------------------------------------

    print()
    print("=" * 80)
    print("FINAL RESULT")
    print("=" * 80)

    print("PDF → Chunking → Embedding pipeline: PASSED")
    print()
    print(f"Characters: {len(text)}")
    print(f"Chunks: {len(chunks)}")
    print(f"Embeddings: {len(embeddings)}")
    print("Dimensions: 384")
    print("Normalized: True")
    print("=" * 80)


if __name__ == "__main__":
    asyncio.run(
        test_pdf_chunk_embedding_pipeline()
    )