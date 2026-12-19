"""Score runs stage by stage against known-answer cases, and calibrate an LLM judge."""

from __future__ import annotations

import csv
from collections.abc import Callable
from pathlib import Path

from pydantic import BaseModel, Field

from harness.harness import RunOutcome, run_question
from harness.model_client import ChatModel
from harness.schemas import Status


class Case(BaseModel):
    case_id: str
    question: str
    user_id: str = "sean"
    expected_status: Status
    expected_value: float | None = None
    expected_sources: set[str] = Field(default_factory=set)


STAGES = ("retrieval", "status", "value", "citations", "completed")


def load_cases(path: Path) -> list[Case]:
    with path.open(newline="", encoding="utf-8") as fh:
        return [
            Case(
                case_id=row["case_id"],
                question=row["question"],
                user_id=row["user_id"],
                expected_status=Status(row["expected_status"]),
                expected_value=float(row["expected_value"]) if row["expected_value"] else None,
                expected_sources={s for s in row["expected_sources"].split(";") if s},
            )
            for row in csv.DictReader(fh)
        ]


def score(case: Case, outcome: RunOutcome) -> dict[str, bool]:
    answer, state = outcome.answer, outcome.state
    retrieved = {ev.source_id for ev in state.tool_result.evidence} if state and state.tool_result else set()
    return {
        "retrieval": case.expected_sources <= retrieved,
        "status": answer.status == case.expected_status,
        "value": (case.expected_value is None and answer.value is None)
        or (
            case.expected_value is not None
            and answer.value is not None
            and abs(answer.value - case.expected_value) < 0.005
        ),
        "citations": case.expected_sources <= set(answer.citations),
        "completed": answer.status != Status.FAILED or case.expected_status == Status.FAILED,
    }


async def evaluate(cases: list[Case], model_for: Callable[[Case], ChatModel]) -> dict[str, tuple[int, int]]:
    """Returns {stage: (passed, total)} so results are always reported with their denominator."""
    totals = {stage: [0, 0] for stage in STAGES}
    for case in cases:
        outcome = await run_question({"question": case.question, "user_id": case.user_id}, model_for(case))
        for stage, ok in score(case, outcome).items():
            totals[stage][0] += int(ok)
            totals[stage][1] += 1
    return {stage: (passed, total) for stage, (passed, total) in totals.items()}


def judge_agreement(judge: list[bool], human: list[bool]) -> dict[str, float]:
    """Compare an LLM judge's pass/fail labels with human labels before trusting the judge."""
    if not human or len(judge) != len(human):
        raise ValueError("judge and human labels must be non-empty and the same length")
    agree = sum(j == h for j, h in zip(judge, human, strict=True))
    human_fails = [j for j, h in zip(judge, human, strict=True) if not h]
    return {
        "agreement": agree / len(human),
        "false_pass_rate": sum(human_fails) / len(human_fails) if human_fails else 0.0,
    }
