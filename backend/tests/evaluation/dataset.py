import json
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID


@dataclass(frozen=True)
class EvaluationCase:
    id: str
    question: str
    expected_document_id: UUID | None
    expected_chunk_indices: frozenset[int]
    should_answer: bool


def load_dataset(
    path: str | Path,
) -> tuple[EvaluationCase, ...]:

    dataset_path = Path(path)

    if not dataset_path.exists():
        raise FileNotFoundError(
            f"Evaluation dataset not found: {dataset_path}"
        )

    with dataset_path.open(
        "r",
        encoding="utf-8",
    ) as file:
        raw_cases = json.load(file)

    if not isinstance(raw_cases, list):
        raise ValueError(
            "Evaluation dataset must contain a JSON array"
        )

    cases: list[EvaluationCase] = []

    for item in raw_cases:

        if not isinstance(item, dict):
            raise ValueError(
                "Each evaluation case must be an object"
            )

        case_id = item.get("id")
        question = item.get("question")

        if not case_id:
            raise ValueError(
                "Evaluation case is missing 'id'"
            )

        if not question:
            raise ValueError(
                f"Evaluation case '{case_id}' "
                "is missing 'question'"
            )

        expected_document_id = item.get(
            "expected_document_id"
        )

        parsed_document_id = (
            UUID(expected_document_id)
            if expected_document_id
            else None
        )

        chunk_indices = item.get(
            "expected_chunk_indices",
            [],
        )

        if not isinstance(
            chunk_indices,
            list,
        ):
            raise ValueError(
                f"Evaluation case '{case_id}' "
                "'expected_chunk_indices' "
                "must be a list"
            )

        should_answer = item.get(
            "should_answer"
        )

        if not isinstance(
            should_answer,
            bool,
        ):
            raise ValueError(
                f"Evaluation case '{case_id}' "
                "'should_answer' must be boolean"
            )

        cases.append(
            EvaluationCase(
                id=str(case_id),
                question=str(question).strip(),
                expected_document_id=(
                    parsed_document_id
                ),
                expected_chunk_indices=frozenset(
                    int(index)
                    for index in chunk_indices
                ),
                should_answer=should_answer,
            )
        )

    if not cases:
        raise ValueError(
            "Evaluation dataset is empty"
        )

    return tuple(cases)