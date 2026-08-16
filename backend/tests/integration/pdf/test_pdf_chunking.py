import asyncio

from app.infrastructure.pdf.extractor import PDFExtractor
from app.infrastructure.chunking.chunker import TextChunker


FILE_PATH = (
    "../storage/tenants/"
    "a750a086-4e2f-4176-8485-c56281c9a6e0/"
    "knowledge-bases/"
    "91c0400a-06d5-4d40-b9b8-b825d0bfbb7b/"
    "8f295202-01ea-4375-a7e5-b68b16d881e9.pdf"
)


async def main() -> None:
    extractor = PDFExtractor()

    text = await extractor.extract_text(FILE_PATH)

    print(f"Extracted characters: {len(text)}")

    chunker = TextChunker(
        chunk_size=1000,
        chunk_overlap=200,
    )

    chunks = chunker.chunk_text(text)

    print(f"Total chunks: {len(chunks)}")
    print("=" * 80)

    for chunk in chunks[:3]:
        print(f"Chunk index: {chunk.chunk_index}")
        print(f"Length: {len(chunk.text)}")
        print("-" * 80)
        print(chunk.text)
        print("=" * 80)


if __name__ == "__main__":
    asyncio.run(main())