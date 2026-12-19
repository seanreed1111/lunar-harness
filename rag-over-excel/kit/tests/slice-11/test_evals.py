"""Slice 11: score the answer key stage by stage, as counts with denominators."""

import json
import re

import pytest

from xlqa.evals import STAGES, Case, evaluate, load_cases, reference_plan
from xlqa.index import Index, build_index
from xlqa.model_client import ModelResult, Usage
from xlqa.workbook import default_data_dir


@pytest.fixture(scope="module")
def index() -> Index:
    return build_index(default_data_dir())


@pytest.fixture(scope="module")
def cases() -> list[Case]:
    return load_cases(default_data_dir() / "answer_key.json")


class OracleModel:
    """Plans the reference calls, then cites every evidence id it was shown (or only the first)."""

    def __init__(self, case: Case, index: Index, cite_all: bool = True) -> None:
        self.case, self.index, self.cite_all = case, index, cite_all
        self.model_id = "oracle"

    async def complete_json(self, messages: list[dict[str, str]]) -> ModelResult:
        if messages[0]["content"].startswith("You plan"):
            data = reference_plan(self.case, self.index).model_dump(mode="json", exclude_none=True)
        else:
            ids = re.findall(r'<(?:fact|evidence) id="([EF]\d+)"', messages[1]["content"])
            status = self.case.expected_status.value
            cited = [] if status == "not_covered" else (ids if self.cite_all else ids[:1])
            data = {"status": status, "explanation": "See the cited cells.", "citations": cited}
        return ModelResult(data=data, raw_text=json.dumps(data), usage=Usage(), latency_ms=0.0, retries=0,
                           model="oracle")


def test_cases_load_from_the_answer_key(cases: list[Case]) -> None:
    assert [c.id for c in cases] == [f"Q-{i}" for i in range(1, 16)]
    q13 = next(c for c in cases if c.id == "Q-13")
    assert q13.expected_status == "not_covered" and q13.required_cells == []


def test_reference_plans_resolve_to_this_index(cases: list[Case], index: Index) -> None:
    plan = reference_plan(cases[0], index)
    assert plan.model_dump(mode="json", exclude_none=True)["calls"][0]["table_id"] == "T9"
    broken = cases[0].model_copy(update={"reference_plan": [{"tool": "lookup", "table": "nope|x|A1",
                                                             "columns": ["A"]}]})
    with pytest.raises(KeyError, match="nope"):
        reference_plan(broken, index)


async def test_a_perfect_model_scores_every_stage(cases: list[Case], index: Index) -> None:
    scores = await evaluate(cases, lambda case: OracleModel(case, index), index)
    assert tuple(scores) == STAGES
    assert scores == {stage: (15, 15) for stage in STAGES}


async def test_a_model_that_under_cites_fails_only_the_citation_stage(cases: list[Case], index: Index) -> None:
    scores = await evaluate(cases, lambda case: OracleModel(case, index, cite_all=False), index)
    assert scores["tools"] == (15, 15) and scores["values"] == (15, 15) and scores["status"] == (15, 15)
    assert scores["citations"][0] < 15  # the answer stage is the one to fix, not retrieval
