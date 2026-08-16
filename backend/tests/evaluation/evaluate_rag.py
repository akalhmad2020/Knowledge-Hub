import asyncio
from pathlib import Path
from uuid import UUID

from app.modules.rag.service import RAGService
from app.modules.retrieval.service import RetrieverService

from tests.evaluation.dataset import load_dataset
from tests.evaluation.metrics import (
    calculate_retrieval_metrics,
)


TENANT_ID = UUID(
    "a750a086-4e2f-4176-8485-c56281c9a6e0"
)

KNOWLEDGE_BASE_ID = UUID(
    "91c0400a-06d5-4d40-b9b8-b825d0bfbb7b"
)


DATASET_PATH = (
    Path(__file__).parent
    / "datasets"
    / "rag_eval.json"
)


async def evaluate_case(
    *,
    retriever,
    rag,
    case,
):

    retrieved_chunks = await retriever.retrieve(
        query=case.question,
        tenant_id=TENANT_ID,
        knowledge_base_id=KNOWLEDGE_BASE_ID,
        retrieval_k=20,
    )

    retrieval_metrics = (
        calculate_retrieval_metrics(
            retrieved_chunks=retrieved_chunks,
            expected_document_id=(
                case.expected_document_id
            ),
            expected_chunk_indices=(
                case.expected_chunk_indices
            ),
        )
    )

    try:

        rag_result = await rag.answer(
            question=case.question,
            tenant_id=TENANT_ID,
            knowledge_base_id=KNOWLEDGE_BASE_ID,
            retrieval_k=20,
            final_k=5,
        )

        rag_error = None

    except Exception as exc:

        rag_result = None
        rag_error = str(exc)

    if rag_result is None:

        no_answer_correct = (
            not case.should_answer
        )

    elif case.should_answer:

        no_answer_correct = (
            rag_result.confidence.can_answer
        )

    else:

        no_answer_correct = (
            not rag_result.confidence.can_answer
        )

    return {
        "retrieval": retrieval_metrics,
        "rag": rag_result,
        "rag_error": rag_error,
        "no_answer_correct": no_answer_correct,
    }


async def main():

    dataset = load_dataset(
        DATASET_PATH
    )

    retriever = RetrieverService()

    rag = RAGService(
        retriever=retriever
    )

    print()
    print("=" * 80)
    print("RAG EVALUATION")
    print("=" * 80)

    print(
        f"Dataset: {DATASET_PATH}"
    )

    print(
        f"Cases: {len(dataset)}"
    )

    total_recall = 0.0
    total_mrr = 0.0
    total_hits = 0
    total_no_answer_correct = 0

    for index, case in enumerate(
        dataset,
        start=1,
    ):

        print()
        print("-" * 80)
        print(
            f"CASE {index}/{len(dataset)}"
        )
        print("-" * 80)

        print(
            f"ID: {case.id}"
        )

        print(
            f"Question: {case.question}"
        )

        result = await evaluate_case(
            retriever=retriever,
            rag=rag,
            case=case,
        )

        retrieval = result[
            "retrieval"
        ]

        rag_result = result[
            "rag"
        ]

        print()
        print("Retrieval:")

        print(
            f"  Recall@20: "
            f"{retrieval.recall_at_k:.3f}"
        )

        print(
            f"  Hit: "
            f"{retrieval.hit}"
        )

        print(
            f"  MRR: "
            f"{retrieval.reciprocal_rank:.3f}"
        )

        if rag_result is None:

            print()
            print("RAG:")
            print(
                f"  ERROR: "
                f"{result['rag_error']}"
            )

        else:

            print()
            print("Confidence:")

            print(
                f"  Level: "
                f"{rag_result.confidence.level}"
            )

            print(
                f"  Score: "
                f"{rag_result.confidence.score:.3f}"
            )

            print(
                f"  Best Reranker: "
                f"{rag_result.confidence.best_score:.4f}"
            )

            print(
                f"  Score Gap: "
                f"{rag_result.confidence.score_gap:.4f}"
            )

            print(
                f"  Can Answer: "
                f"{rag_result.confidence.can_answer}"
            )

            print()
            print("Reranked Sources:")

            if not rag_result.chunks:

                print("  None")

            else:

                for rank, chunk in enumerate(
                    rag_result.chunks,
                    start=1,
                ):

                    reranker_score = (
                        "N/A"
                        if chunk.reranker_score is None
                        else (
                            f"{chunk.reranker_score:.4f}"
                        )
                    )

                    print(
                        f"  {rank}. "
                        f"Document={chunk.document_id} "
                        f"Chunk={chunk.chunk_index} "
                        f"Retrieval="
                        f"{chunk.retrieval_score:.4f} "
                        f"Reranker="
                        f"{reranker_score}"
                    )

        print()
        print("No-Answer Decision:")

        print(
            f"  Expected Answer: "
            f"{case.should_answer}"
        )

        print(
            f"  Correct: "
            f"{result['no_answer_correct']}"
        )

        total_recall += (
            retrieval.recall_at_k
        )

        total_mrr += (
            retrieval.reciprocal_rank
        )

        if retrieval.hit:
            total_hits += 1

        if result[
            "no_answer_correct"
        ]:
            total_no_answer_correct += 1

    # --------------------------------------------------
    # Aggregate metrics
    # --------------------------------------------------

    total_cases = len(dataset)

    average_recall = (
        total_recall
        / total_cases
    )

    average_mrr = (
        total_mrr
        / total_cases
    )

    hit_rate = (
        total_hits
        / total_cases
    )

    no_answer_accuracy = (
        total_no_answer_correct
        / total_cases
    )

    print()
    print()
    print("=" * 80)
    print("AGGREGATE METRICS")
    print("=" * 80)

    print(
        f"Cases: "
        f"{total_cases}"
    )

    print(
        f"Average Recall@20: "
        f"{average_recall:.3f}"
    )

    print(
        f"MRR: "
        f"{average_mrr:.3f}"
    )

    print(
        f"Hit Rate: "
        f"{hit_rate:.3f}"
    )

    print(
        f"No-Answer Accuracy: "
        f"{no_answer_accuracy:.3f}"
    )

    print("=" * 80)


if __name__ == "__main__":
    asyncio.run(main())