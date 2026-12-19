"""Slice 1: the contracts. Citations and provenance are defined before any code that produces them."""

import pytest
from pydantic import ValidationError

from xlqa.schemas import Answer, CellRef, DraftAnswer, Evidence, Plan, RunMetadata, Status, quote_sheet


def ref(sheet: str = "Loan Tape", cell: str = "H10") -> CellRef:
    return CellRef(file="loan_tape_2026Q3_FINAL.xlsx", sheet=sheet, cell=cell, row=int(cell[1:]), column=cell[0])


def test_status_values_are_exact() -> None:
    assert [s.value for s in Status] == ["answered", "no_match", "not_covered", "failed"]


def test_sheet_names_are_quoted_like_excel() -> None:
    assert quote_sheet("Tracker") == "Tracker"
    assert quote_sheet("Loan Tape") == "'Loan Tape'"
    assert quote_sheet("Quarterly P&L") == "'Quarterly P&L'"
    assert quote_sheet("Bob's") == "'Bob''s'"


def test_a_cell_label_names_file_sheet_and_cell() -> None:
    r = ref()
    assert r.address == "'Loan Tape'!H10"
    assert r.label == "loan_tape_2026Q3_FINAL.xlsx 'Loan Tape'!H10"


def test_a_cell_ref_must_agree_with_its_row_and_column() -> None:
    with pytest.raises(ValidationError):
        CellRef(file="f.xlsx", sheet="S", cell="H10", row=9, column="H")
    with pytest.raises(ValidationError):
        CellRef(file="f.xlsx", sheet="S", cell="H10", row=10, column="G")
    with pytest.raises(ValidationError):
        CellRef(file="f.xlsx", sheet="S", cell="h10", row=10, column="h")


def test_evidence_carries_provenance_and_is_frozen() -> None:
    ev = Evidence(evidence_id="E1", kind="cell", ref=ref(), label=ref().label, text="t", file_sha256="ab" * 32)
    assert ev.version_role == "governing" and ev.conflicts == [] and ev.origin == "stored"
    with pytest.raises(ValidationError):
        ev.__setattr__("display", "changed")
    with pytest.raises(ValidationError):
        Evidence.model_validate({**ev.model_dump(), "invented": 1})


def test_the_model_cannot_write_sources_or_claim_failure() -> None:
    ok = DraftAnswer.model_validate({"status": "answered", "explanation": "x", "citations": ["E1"]})
    assert ok.citations == ["E1"]
    with pytest.raises(ValidationError):
        DraftAnswer.model_validate({"status": "answered", "explanation": "x", "sources": [{"file": "a.xlsx"}]})
    with pytest.raises(ValidationError):
        DraftAnswer.model_validate({"status": "failed", "explanation": "x"})


def test_a_plan_has_one_to_four_calls_and_none_stands_alone() -> None:
    lookup = {"tool": "lookup", "table_id": "T1", "columns": ["Revenue"]}
    none = {"tool": "none", "reason": "not in the workbooks"}
    assert len(Plan.model_validate({"calls": [lookup, lookup]}).calls) == 2
    assert Plan.model_validate({"calls": [none]}).calls[0].tool == "none"
    for bad in ({"calls": []}, {"calls": [lookup] * 5}, {"calls": [lookup, none]}):
        with pytest.raises(ValidationError):
            Plan.model_validate(bad)


def test_unknown_tool_and_extra_arguments_are_rejected() -> None:
    with pytest.raises(ValidationError):
        Plan.model_validate({"calls": [{"tool": "sql", "query": "select 1"}]})
    with pytest.raises(ValidationError):
        Plan.model_validate({"calls": [{"tool": "lookup", "table_id": "T1", "columns": ["A"], "limit": 5}]})


def test_every_answer_carries_run_metadata() -> None:
    with pytest.raises(ValidationError):
        Answer.model_validate({"status": "answered"})
    a = Answer(status=Status.NOT_COVERED, metadata=RunMetadata(run_id="abc", started_at="2026-12-18T00:00:00Z"))
    assert a.sources == [] and a.consulted == [] and a.facts == []
