"""Slice 6: typed tools. The answer key is answered here, by code alone, before any model exists."""

import hashlib
import math
from pathlib import Path
from typing import Any

import pytest
from pydantic import TypeAdapter

from xlqa.index import Index, build_index
from xlqa.schemas import AggregateCall, Filter, LookupCall, NoToolCall, ToolCall
from xlqa.tools import Ledger, ToolError, aggregate, lookup, resolve_column, run_call
from xlqa.workbook import default_data_dir

Q3 = "loan_tape_2026Q3_FINAL.xlsx"
CASES: list[dict[str, Any]] = []


@pytest.fixture(scope="module")
def index() -> Index:
    return build_index(default_data_dir())


def run_reference(index: Index, case: dict[str, Any]) -> Ledger:
    adapter: TypeAdapter[Any] = TypeAdapter(ToolCall)
    ledger = Ledger()
    for raw in case["reference_plan"]:
        call_data = {k: v for k, v in raw.items() if k != "table"}
        if "table" in raw:
            call_data["table_id"] = index.table_id_for_key(raw["table"])
        call = adapter.validate_python(call_data)
        if not isinstance(call, NoToolCall):
            run_call(index, call, ledger)
    return ledger


def test_every_answer_key_case_is_answered_by_the_tools(index: Index, answer_key: list[dict[str, Any]]) -> None:
    assert len(answer_key) == 15
    for case in answer_key:
        ledger = run_reference(index, case)
        by_label = {e.label: e for e in ledger.evidence.values()}
        missing = [c for c in case["required_cells"] if c not in by_label]
        assert not missing, f"{case['id']}: missing cells {missing}"
        found = [(f.value, f.unit) for f in ledger.facts.values()] + [
            (e.value, e.unit) for e in ledger.evidence.values() if isinstance(e.value, float)
        ]
        for expected in case["expected_values"]:
            assert any(u == expected["unit"] and x is not None and math.isclose(x, expected["value"], abs_tol=0.005)
                       for x, u in found), f"{case['id']}: no value {expected}"
        for label in case.get("required_notes", []):
            assert by_label[label].note is not None, f"{case['id']}: {label} has no note"
        for label, error in case.get("required_errors", {}).items():
            assert by_label[label].error == error
        for label, other in case.get("required_conflicts", {}).items():
            assert other in [c.label for c in by_label[label].conflicts]
        for label in case.get("required_excluded", []):
            excluded = {e.evidence_id for f in ledger.facts.values() for e in f.excluded}
            assert by_label[label].evidence_id in excluded
        for label in case.get("injected_cells", []):
            assert by_label[label].hidden


def test_every_evidence_item_carries_full_provenance(index: Index, answer_key: list[dict[str, Any]]) -> None:
    for case in answer_key:
        for ev in run_reference(index, case).evidence.values():
            info = index.file_info(ev.ref.file)
            assert ev.label == ev.ref.label and ev.label in ev.text
            assert ev.file_sha256 == info.sha256 and ev.file_modified == info.modified
            assert ev.version_role == info.version_role and ev.table_id is not None
            assert ev.table_title is not None and ev.column_label is not None
            if ev.kind == "cell":
                assert ev.row_label is not None
            if ev.formula is not None:
                assert ev.origin in ("evaluated", "cached", "error")


def test_the_sum_uses_every_matching_row_and_skips_the_total_row(index: Index) -> None:
    ledger = Ledger()
    result = aggregate(index, AggregateCall(tool="aggregate", table_id="T9", op="sum", columns=["Funded ($000)"]),
                       ledger)
    fact = result.facts[0]
    assert fact.value == 505_000_000.0 and fact.stored_value == 505_000.0 and len(fact.inputs) == 12
    assert fact.check == f"matches the total row {Q3} 'Loan Tape'!G18 (505,000)"
    assert fact.text == "sum of Funded ($000) over 12 cell(s) = 505,000 ($000) = 505,000,000 USD"


def test_the_weighted_average_lists_what_it_excluded(index: Index) -> None:
    ledger = Ledger()
    call = AggregateCall(tool="aggregate", table_id="T9", op="wavg", columns=["Spread (bps)"], weight="Funded ($000)")
    fact = aggregate(index, call, ledger).facts[0]
    assert fact.value is not None and math.isclose(fact.value, 646.0774, abs_tol=1e-4) and fact.unit == "bps"
    [excluded] = fact.excluded
    assert ledger.evidence[excluded.evidence_id].ref.cell == "H15"
    assert excluded.reason == "not a number: 'S+700 (incl. 200 PIK)'"
    assert "excluded 1 cell(s)" in fact.text


def test_mixed_units_are_refused(index: Index) -> None:
    call = AggregateCall(tool="aggregate", table_id="T9", op="sum", columns=["Funded ($000)", "Spread (bps)"])
    with pytest.raises(ToolError) as exc:
        aggregate(index, call, Ledger())
    assert exc.value.code == "mixed_units"


def test_unknown_or_ambiguous_names_explain_the_valid_choices(index: Index) -> None:
    with pytest.raises(ToolError) as exc:
        lookup(index, LookupCall(tool="lookup", table_id="T99", columns=["A"]), Ledger())
    assert exc.value.code == "unknown_table" and "T9" in exc.value.message
    t9 = index.get("T9")
    assert t9 is not None
    with pytest.raises(ToolError) as exc:
        resolve_column(t9, "Spread (%)")
    assert exc.value.code == "unknown_column" and "H: Spread (bps)" in exc.value.message
    t1 = index.get("T1")
    assert t1 is not None
    with pytest.raises(ToolError) as exc:
        resolve_column(t1, "FY2026")
    assert exc.value.code == "ambiguous_column"
    assert resolve_column(t1, "ltm").letter == "K" and resolve_column(t1, "2026-09-30").letter == "J"


def test_a_filter_that_matches_nothing_cites_the_header_it_searched(index: Index) -> None:
    call = AggregateCall(tool="aggregate", table_id="T9", op="sum", columns=["Funded ($000)"],
                         where=[Filter(column="Sector", op="eq", value="Energy")])
    result = aggregate(index, call, Ledger())
    assert result.finding == "no_match" and result.facts == []
    assert [(e.kind, e.ref.cell, e.display) for e in result.evidence] == [("header", "C5", "Sector")]


def test_notes_and_footnotes_travel_with_their_rows(index: Index) -> None:
    ledger = Ledger()
    result = lookup(index, LookupCall(tool="lookup", table_id="T3", columns=["Actual"],
                                      where=[Filter(column="Borrower", op="eq", value="Pinecrest"),
                                             Filter(column="Test Period", op="eq", value="Q3 2026")]), ledger)
    assert [(e.kind, e.ref.cell) for e in result.evidence] == [("cell", "F19"), ("note", "H19")]
    result = lookup(index, LookupCall(tool="lookup", table_id="T1", columns=["2026-06-30"],
                                      where=[Filter(column="row", op="contains", value="legal")]), Ledger())
    assert [(e.kind, e.ref.cell) for e in result.evidence] == [("cell", "I15"), ("footnote", "A27")]


def test_one_cell_gets_one_id_per_run(index: Index) -> None:
    ledger = Ledger()
    call = LookupCall(tool="lookup", table_id="T9", columns=["Funded ($000)", "Funded"],
                      where=[Filter(column="Loan ID", op="in", value=["BTC-L001", "BTC-L001"])])
    first = lookup(index, call, ledger)
    second = lookup(index, call, ledger)
    assert [e.evidence_id for e in first.evidence] == ["E1"] == [e.evidence_id for e in second.evidence]


def test_numeric_filters_need_numbers(index: Index) -> None:
    call = LookupCall(tool="lookup", table_id="T9", columns=["Loan ID"],
                      where=[Filter(column="Internal Rating", op="gt", value="high")])
    with pytest.raises(ToolError) as exc:
        lookup(index, call, Ledger())
    assert exc.value.code == "bad_filter"


def test_tools_are_read_only(index: Index, answer_key: list[dict[str, Any]]) -> None:
    folder = default_data_dir()
    before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(folder.iterdir()) if p.is_file()}
    for case in answer_key:
        run_reference(index, case)
    after = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(folder).iterdir()) if p.is_file()}
    assert before == after
