from ollama import AsyncClient


class LLMService:
    """
    Infrastructure service responsible for communicating
    with the configured Large Language Model.

    Currently backed by Ollama.

    Responsibilities:

        - Send system/user messages to the LLM
        - Return the generated text
        - Hide Ollama-specific implementation details
          from the application layer
    """

    DEFAULT_HOST = "http://127.0.0.1:11434"
    DEFAULT_MODEL = "qwen2.5:3b"

    def __init__(
        self,
        *,
        model: str = DEFAULT_MODEL,
        host: str = DEFAULT_HOST,
        client: AsyncClient | None = None,
    ) -> None:

        model = model.strip()

        if not model:
            raise ValueError(
                "LLM model cannot be empty"
            )

        self.model = model

        self.client = (
            client
            or AsyncClient(host=host)
        )

    async def generate(
        self,
        *,
        system: str,
        user: str,
    ) -> str:
        """
        Generate an answer from the LLM.

        The caller provides the already constructed
        system and user messages.
        """

        if not system.strip():
            raise ValueError(
                "System prompt cannot be empty"
            )

        if not user.strip():
            raise ValueError(
                "User prompt cannot be empty"
            )

        response = await self.client.chat(
            model=self.model,
            messages=[
                {
                    "role": "system",
                    "content": system,
                },
                {
                    "role": "user",
                    "content": user,
                },
            ],
        )

        try:
            content = response["message"]["content"]
        except (KeyError, TypeError) as exc:
            raise RuntimeError(
                "LLM returned an invalid response"
            ) from exc

        answer = str(content).strip()

        if not answer:
            raise RuntimeError(
                "LLM returned an empty response"
            )

        return answer