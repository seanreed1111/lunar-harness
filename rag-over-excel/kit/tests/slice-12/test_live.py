"""Slice 12: end to end with the real Mistral model. Costs tokens. Deselected unless you pass -m live."""

import os

import pytest

from xlqa.harness import ask
from xlqa.index import build_index
from xlqa.model_client import MistralClient, ModelConfig
from xlqa.schemas import Answer, Status
from xlqa.workbook import default_data_dir

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(
        os.getenv("MISTRAL_API_KEY", "") == "" or os.getenv("MISTRAL_MODEL", "") == "",
        reason="set MISTRAL_API_KEY and MISTRAL_MODEL to run live tests",
    ),
]


async def _ask(question: str) -> Answer:
    client = MistralClient(ModelConfig.from_env())
    try:
        outcome = await ask({"question": question}, client, index=build_index(default_data_dir()))
    finally:
        await client.aclose()
    return outcome.answer


async def test_live_q1_single_cell_with_its_citation() -> None:
    a = await _ask("What is the spread on Meridian's term loan?")
    assert a.status == Status.ANSWERED
    assert "loan_tape_2026Q3_FINAL.xlsx 'Loan Tape'!H10" in {s.label for s in a.sources}
    assert all(s.file_sha256 and s.table_id for s in a.sources)


async def test_live_q2_total_is_computed_by_code_and_every_row_is_cited() -> None:
    a = await _ask("What is our total funded exposure to Industrials?")
    assert a.status == Status.ANSWERED
    assert 85_500_000.0 in [f.value for f in a.facts]
    cells = {s.label for s in a.sources}
    assert {f"loan_tape_2026Q3_FINAL.xlsx 'Loan Tape'!{c}" for c in ("G9", "G14", "G17")} <= cells


async def test_live_q13_not_covered_invents_nothing() -> None:
    a = await _ask("What is Meridian's ARR?")
    assert a.status in (Status.NOT_COVERED, Status.NO_MATCH)
    assert a.facts == []
