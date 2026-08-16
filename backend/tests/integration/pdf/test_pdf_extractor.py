import asyncio

from app.infrastructure.pdf.extractor import PDFExtractor


file_path = (
    "../storage/tenants/"
    "a750a086-4e2f-4176-8485-c56281c9a6e0/"
    "knowledge-bases/"
    "91c0400a-06d5-4d40-b9b8-b825d0bfbb7b/"
    "8f295202-01ea-4375-a7e5-b68b16d881e9.pdf"
)


async def main():
    extractor = PDFExtractor()

    text = await extractor.extract_text(file_path)

    print("=" * 80)
    print("EXTRACTED TEXT")
    print("=" * 80)

    print(text[:5000])

    print("=" * 80)
    print(f"Total characters: {len(text)}")
    print("=" * 80)


if __name__ == "__main__":
    asyncio.run(main())