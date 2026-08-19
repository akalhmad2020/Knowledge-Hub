import asyncio

from app.infrastructure.llm.ollama import OllamaService


async def main():
    llm = OllamaService()

    answer = await llm.generate(
        prompt=(
            "Answer only with: "
            "KnowledgeHub Ollama integration works."
        )
    )

    print(answer)


if __name__ == "__main__":
    asyncio.run(main())

