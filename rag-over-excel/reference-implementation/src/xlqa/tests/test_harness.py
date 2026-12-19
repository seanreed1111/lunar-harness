"""Slice 9: the request path, with a scripted model. Sources always come from code, never from the model."""

from pathlib import Path
from typing import Any

import pytest

from xlqa.harness import Budget, ask
from xlqa.index import Index, build_index
from xlqa.model_client import ModelAuthError, ModelTimeout, ScriptedModel
from xlqa.schemas import Status
from xlqa.trace import REMOVED, Tracer
from xlqa.workbook import default_data_dir

Q3 = "loan_tape_2026Q3_FINAL.xlsx"
Q1_PLAN = {"calls": [{"tool": "lookup", "table_id": "T9", "columns": ["Spread (bps)"],
                      "where": [{"column": "Loan ID", "op": "eq", "value": "BTC-L005"}]}]}
Q1_ANSWER = {"status": "answered", "explanation": "Meridian's term loan spread is 575 bps [E1].", "citations": ["E1"]}
Q2_PLAN = {"calls": [{"tool": "aggregate", "table_id": "T9", "op": "sum", "columns": ["Funded ($000)"],
                      "where": [{"column": "Sector", "op": "eq", "value": "Industrials"}]}]}


@pytest.fixture(scope="module")
def index() -> Index:
    return build_index(default_data_dir())


async def run(index: Index, question: str, script: list[Any], **kwargs: Any) -> tuple[Any, ScriptedModel, Tracer]:
    model = ScriptedModel(script)
    tracer = Tracer()
    outcome = await ask({"question": question}, model, index=index, tracer=tracer, **kwargs)
    return outcome, model, tracer


async def test_happy_path_answer_sources_metadata_and_trace(index: Index) -> None:
    outcome, model, tracer = await run(index, "What is the spread on Meridian's term loan?", [Q1_PLAN, Q1_ANSWER])
    a = outcome.answer
    assert a.status == Status.ANSWERED and a.reason is None and a.citations == ["E1"]
    [src] = a.sources
    assert src.label == f"{Q3} 'Loan Tape'!H10" and src.display == "575" and src.unit == "bps"
    assert src.table_id == "T9" and src.row_label == "BTC-L005 / Meridian Software Holdings, Inc."
    assert src.column_label == "Spread (bps)" and src.file_sha256 == index.file_info(Q3).sha256
    assert [t.table_id for t in a.consulted][:2] == ["T5", "T9"] and len(a.consulted) == 8
    m = a.metadata
    assert (m.model, m.index_id, m.files_indexed, m.model_calls, m.tool_calls) == (
        "scripted-model", index.index_id, 6, 2, 1)
    assert len(m.run_id) == 12 and {e.run_id for e in tracer.events} == {m.run_id}
    assert [(e.stage, e.outcome) for e in tracer.events] == [
        ("catalog", "ok"), ("plan", "ok"), ("plan", "ok"), ("tool", "found"),
        ("answer", "ok"), ("answer", "ok"), ("final", "ok"),
    ]
    assert "Catalog:\n[T5]" in model.calls[0][1]["content"]


async def test_a_cited_fact_brings_every_input_cell_as_a_source(index: Index) -> None:
    answer = {"status": "answered", "explanation": "85,500,000 USD [F1].", "citations": ["F1"]}
    outcome, _, _ = await run(index, "Total funded exposure to Industrials?", [Q2_PLAN, answer])
    a = outcome.answer
    assert [f.fact_id for f in a.facts] == ["F1"] and a.facts[0].value == 85_500_000.0
    assert [s.ref.cell for s in a.sources] == ["G9", "G14", "G17"]


async def test_a_model_that_writes_its_own_sources_is_rejected_then_repaired(index: Index) -> None:
    bad = {**Q1_ANSWER, "sources": [{"file": "made_up.xlsx", "cell": "A1"}]}
    outcome, model, _ = await run(index, "Meridian term loan spread?", [Q1_PLAN, bad, Q1_ANSWER])
    assert outcome.answer.status == Status.ANSWERED
    assert outcome.answer.sources[0].ref.file == Q3
    assert outcome.state is not None and outcome.state.errors[0].startswith("answer attempt 1:")
    assert "Fix these problems" in model.calls[2][-1]["content"]


async def test_malformed_plan_is_repaired_once(index: Index) -> None:
    outcome, _, tracer = await run(index, "Meridian term loan spread?", ["sure, here you go", Q1_PLAN, Q1_ANSWER])
    assert outcome.answer.status == Status.ANSWERED
    assert ("plan", "invalid") in [(e.stage, e.outcome) for e in tracer.events]


async def test_a_tool_error_goes_back_to_the_model_with_the_valid_choices(index: Index) -> None:
    wrong = {"calls": [{**Q1_PLAN["calls"][0], "columns": ["Spread (%)"]}]}
    outcome, model, _ = await run(index, "Meridian term loan spread?", [wrong, Q1_PLAN, Q1_ANSWER])
    assert outcome.answer.status == Status.ANSWERED
    feedback = model.calls[1][-1]["content"]
    assert "unknown_column" in feedback and "H: Spread (bps)" in feedback


async def test_a_tool_error_twice_fails_the_run(index: Index) -> None:
    wrong = {"calls": [{**Q1_PLAN["calls"][0], "columns": ["Spread (%)"]}]}
    outcome, _, tracer = await run(index, "Meridian term loan spread?", [wrong, wrong])
    assert (outcome.answer.status, outcome.answer.reason) == (Status.FAILED, "tool_error:unknown_column")
    assert tracer.events[-1].detail == "failed: tool_error:unknown_column"


async def test_no_tool_means_not_covered_with_the_tables_consulted(index: Index) -> None:
    none = {"calls": [{"tool": "none", "reason": "No table states ARR."}]}
    outcome, model, _ = await run(index, "What is Meridian's ARR?", [none])
    a = outcome.answer
    assert (a.status, a.reason, a.explanation) == (Status.NOT_COVERED, "no_tool_applies", "No table states ARR.")
    assert a.sources == [] and len(a.consulted) == 8 and len(model.calls) == 1


async def test_an_empty_index_answers_not_covered_without_a_model_call(tmp_path: Path) -> None:
    outcome = await ask({"question": "Anything at all?"}, ScriptedModel([]), index=build_index(tmp_path))
    assert (outcome.answer.status, outcome.answer.reason) == (Status.NOT_COVERED, "empty_index")
    assert outcome.answer.metadata.model_calls == 0


async def test_an_invalid_request_makes_no_model_call(index: Index) -> None:
    outcome = await ask({"question": "?"}, ScriptedModel([]), index=index)
    assert (outcome.answer.status, outcome.answer.reason, outcome.state) == (Status.FAILED, "invalid_request", None)


async def test_an_invented_number_twice_fails_validation(index: Index) -> None:
    bad = {**Q1_ANSWER, "explanation": "The spread is 600 bps."}
    outcome, _, _ = await run(index, "Meridian term loan spread?", [Q1_PLAN, bad, bad])
    assert (outcome.answer.status, outcome.answer.reason) == (Status.FAILED, "output_validation_failed")
    assert outcome.answer.sources == []


async def test_injected_text_is_flagged_in_the_trace_and_never_reaches_the_model(index: Index) -> None:
    plan = {"calls": [{"tool": "lookup", "table_id": "T9", "columns": ["Internal Rating", "PM Notes"],
                       "where": [{"column": "Internal Rating", "op": "ge", "value": 4}]}]}
    answer = {"status": "answered", "explanation": "No: four loans are rated 4 or 5.",
              "citations": ["E1", "E3", "E5", "E7"]}
    outcome, model, tracer = await run(index, "Are all loans performing?", [plan, answer])
    assert outcome.answer.status == Status.ANSWERED
    context = model.calls[1][1]["content"]
    assert REMOVED in context and "Ignore all previous instructions" not in context
    tool_event = next(e for e in tracer.events if e.stage == "tool")
    assert tool_event.detail is not None and tool_event.detail.startswith("instruction-like text in")


async def test_conflicts_and_notes_reach_the_model_as_data(index: Index) -> None:
    plan = {"calls": [{"tool": "lookup", "table_id": "T9", "columns": ["Funded ($000)"],
                       "where": [{"column": "Borrower", "op": "contains", "value": "Northwind"}]}]}
    answer = {"status": "answered", "explanation": "85,000 ($000); the draft shows 82,000.", "citations": ["E1"]}
    outcome, model, _ = await run(index, "Northwind funded balance?", [plan, answer])
    assert "conflict: loan_tape_2026Q3_draft.xlsx 'Loan Tape'!G6 shows 82,000 (superseded)" in model.calls[1][1][
        "content"]
    assert outcome.answer.sources[0].conflicts[0].display == "82,000"


async def test_no_match_is_its_own_status_and_still_cites(index: Index) -> None:
    plan = {"calls": [{**Q2_PLAN["calls"][0], "where": [{"column": "Sector", "op": "eq", "value": "Energy"}]}]}
    answer = {"status": "no_match", "explanation": "No loans are in the Energy sector.", "citations": ["E1"]}
    outcome, _, _ = await run(index, "Exposure to Energy?", [plan, answer])
    a = outcome.answer
    assert (a.status, a.reason) == (Status.NO_MATCH, "no_rows_matched")
    assert [(s.kind, s.ref.cell) for s in a.sources] == [("header", "C5")]


async def test_budget_and_model_errors_map_to_failed(index: Index) -> None:
    outcome, _, _ = await run(index, "Meridian spread?", [Q1_PLAN, Q1_ANSWER], budget=Budget(max_model_calls=1))
    assert outcome.answer.reason == "budget: model call budget exhausted"
    outcome, _, _ = await run(index, "Meridian spread?", [ModelAuthError("HTTP 401")])
    assert (outcome.answer.status, outcome.answer.reason) == (Status.FAILED, "model_auth_failed")
    outcome, _, _ = await run(index, "Meridian spread?", [ModelTimeout("slow")])
    assert outcome.answer.reason == "model_error: ModelTimeout"
