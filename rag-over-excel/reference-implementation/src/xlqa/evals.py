"""Score runs against the answer key, stage by stage, as counts with denominators."""

import json
import math
from collections.abc import Callable
from pathlib import Path
from typing import Any

from pydantic import BaseModel, TypeAdapter

from xlqa.harness import RunOutcome, ask
from xlqa.index import Index
from xlqa.model_client import ChatModel
from xlqa.schemas import AggregateCall, LookupCall, Plan, Status, ToolCall

STAGES = ("catalog", "tools", "values", "citations", "status")


class ExpectedValue(BaseModel):
    value: float
    unit: str


class Case(BaseModel):
    id: str
    question: str
    expected_status: Status
    reference_plan: list[dict[str, Any]]
    expected_values: list[ExpectedValue] = []
    required_cells: list[str] = []
    required_notes: list[str] = []
    required_excluded: list[str] = []
    required_conflicts: dict[str, str] = {}
    required_errors: dict[str, str] = {}
    injected_cells: list[str] = []
    tests: str = ""


def load_cases(path: Path) -> list[Case]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return [Case.model_validate(c) for c in data["cases"]]


def reference_plan(case: Case, index: Index) -> Plan:
    """The case's typed calls, with stable table keys turned into this index's table ids."""
    adapter: TypeAdapter[Any] = TypeAdapter(ToolCall)
    calls = []
    for raw in case.reference_plan:
        call = dict(raw)
        if "table" in call:
            key = call.pop("table")
            table_id = index.table_id_for_key(key)
            if table_id is None:
                raise KeyError(f"{case.id}: no table with key {key!r}")
            call["table_id"] = table_id
        calls.append(adapter.validate_python(call))
    return Plan(calls=calls)


def reference_tables(case: Case, index: Index) -> set[str]:
    plan = reference_plan(case, index)
    return {c.table_id for c in plan.calls if isinstance(c, LookupCall | AggregateCall)}


def score(case: Case, outcome: RunOutcome, index: Index) -> dict[str, bool]:
    state = outcome.state
    evidence = [e for r in state.results for e in r.evidence] if state is not None else []
    facts = [f for r in state.results for f in r.facts] if state is not None else []
    labels = {e.label for e in evidence}
    found: list[tuple[float, str]] = []
    for f in facts:
        if f.value is not None:
            found.append((f.value, str(f.unit)))
    for e in evidence:
        if isinstance(e.value, float):
            found.append((e.value, str(e.unit)))
    cited = {s.label for s in outcome.answer.sources}
    catalog = set(state.catalog) if state is not None else set()
    return {
        "catalog": reference_tables(case, index) <= catalog,
        "tools": set(case.required_cells) <= labels,
        "values": all(any(u == v.unit and math.isclose(x, v.value, abs_tol=0.005) for x, u in found)
                      for v in case.expected_values),
        "citations": set(case.required_cells) <= cited,
        "status": outcome.answer.status == case.expected_status,
    }


async def evaluate(
    cases: list[Case], model_for: Callable[[Case], ChatModel], index: Index
) -> dict[str, tuple[int, int]]:
    totals = {stage: [0, 0] for stage in STAGES}
    for case in cases:
        outcome = await ask({"question": case.question}, model_for(case), index=index)
        for stage, passed in score(case, outcome, index).items():
            totals[stage][0] += int(passed)
            totals[stage][1] += 1
    return {stage: (p, t) for stage, (p, t) in totals.items()}
