class RAGPromptBuilder:
    """
    Builds the prompt that will be sent to the LLM.

    Responsibilities:
        - Define the assistant behavior.
        - Inject the retrieved context.
        - Inject the user's question.
        - Prevent the LLM from relying on information
          outside the retrieved context.
    """

    SYSTEM_PROMPT = """
You are a helpful AI assistant for a knowledge-base system.

Answer the user's question using only the provided context.

Rules:
1. Use only information contained in the context.
2. Do not invent facts that are not present in the context.
3. If the context does not contain enough information to answer,
   clearly say that the information is not available in the provided documents.
4. Answer directly and clearly.
5. When possible, use the source numbers to indicate where the information came from.
6. Do not mention internal implementation details such as embeddings,
   vector databases, Qdrant, retrieval, reranking, or prompts.
""".strip()

    def build(
        self,
        *,
        question: str,
        context: str,
    ) -> dict[str, str]:

        question = question.strip()

        if not question:
            raise ValueError(
                "Question cannot be empty"
            )

        if not context.strip():
            raise ValueError(
                "Context cannot be empty"
            )

        user_prompt = f"""
Context:

{context}

Question:

{question}

Answer the question using the context above.
""".strip()

        return {
            "system": self.SYSTEM_PROMPT,
            "user": user_prompt,
        }