from pathlib import Path

import pymupdf


class PDFExtractor:
    async def extract_text(
        self,
        file_path: str | Path,
    ) -> str:

        path = Path(file_path)

        if not path.is_file():
            raise FileNotFoundError(
                f"PDF file not found: {path}"
            )

        if path.suffix.lower() != ".pdf":
            raise ValueError(
                "Only PDF files are supported"
            )

        try:
            document = pymupdf.open(path)

            try:
                pages: list[str] = []

                for page in document:
                    text = page.get_text("text")

                    if text and text.strip():
                        pages.append(text.strip())

                return "\n\n".join(pages)

            finally:
                document.close()

        except pymupdf.FileDataError as exc:
            raise ValueError(
                f"Invalid or corrupted PDF: {path.name}"
            ) from exc