from functools import lru_cache

from sentence_transformers import SentenceTransformer


class EmbeddingService:
    """
    Shared embedding service.

    The SentenceTransformer model is loaded once and reused
    for all embedding requests within the API process.
    """

    DEFAULT_MODEL = "all-MiniLM-L6-v2"

    def __init__(
        self,
        *,
        model_name: str = DEFAULT_MODEL,
    ) -> None:
        self.model = SentenceTransformer(
            model_name,
            device="cpu",
        )

    def create_embedding(
        self,
        text: str,
    ) -> list[float]:
        """
        Create a normalized embedding for a single text.
        """

        if not text or not text.strip():
            raise ValueError("Text cannot be empty")

        embedding = self.model.encode(
            text,
            normalize_embeddings=True,
        )

        return embedding.tolist()

    def create_embeddings(
        self,
        texts: list[str],
    ) -> list[list[float]]:
        """
        Create normalized embeddings for multiple texts.
        """

        if not texts:
            return []

        if any(
            not text or not text.strip()
            for text in texts
        ):
            raise ValueError(
                "Texts cannot contain empty values"
            )

        embeddings = self.model.encode(
            texts,
            normalize_embeddings=True,
        )

        return embeddings.tolist()


@lru_cache(maxsize=1)
def get_embedding_service() -> EmbeddingService:
    """
    Return the shared EmbeddingService instance.

    The SentenceTransformer model is loaded only once
    per API process.
    """

    return EmbeddingService()