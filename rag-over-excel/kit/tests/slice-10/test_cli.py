"""Slice 10: the command line. Progress first, then the answer, then every source with its metadata."""

import io
import json
from pathlib import Path

import pytest

from xlqa.cli import USAGE, main
from xlqa.model_client import ScriptedModel
from xlqa.schemas import Answer, Status
from xlqa.workbook import default_data_dir

Q1_PLAN = {"calls": [{"tool": "lookup", "table_id": "T9", "columns": ["Spread (bps)"],
                      "where": [{"column": "Loan ID", "op": "eq", "value": "BTC-L005"}]}]}
Q1_ANSWER = {"status": "answered", "explanation": "Meridian's term loan spread is 575 bps [E1].", "citations": ["E1"]}


def run(argv: list[str], script: list[object] | None = None, data_dir: Path | None = None) -> tuple[int, str]:
    out = io.StringIO()
    code = main(argv, model_factory=lambda: ScriptedModel(script or []), data_dir=data_dir or default_data_dir(),
                out=out)
    return code, out.getvalue()


@pytest.mark.parametrize("argv", [[], ["help"], ["ask"], ["ask", "   "], ["ask", "--json"]])
def test_bad_usage_prints_usage_and_does_nothing(argv: list[str]) -> None:
    code, text = run(argv)
    assert code == 2 and text == USAGE + "\n"


def test_index_reports_what_it_indexed_and_skipped() -> None:
    code, text = run(["index"])
    assert code == 0
    assert text.startswith("Indexed 6 files, 14 sheets, 16 tables, ")
    assert "superseded: loan_tape_2026Q3_draft.xlsx" in text
    assert "skipped: loan_tape_2026Q3_FINAL.xlsx / Q2 working (do not use): hidden scratch sheet" in text


def test_index_of_an_empty_folder_reports_zero(tmp_path: Path) -> None:
    code, text = run(["index"], data_dir=tmp_path)
    assert code == 0 and text.startswith("Indexed 0 files, 0 sheets, 0 tables, 0 data rows")


def test_ask_prints_progress_answer_and_full_sources() -> None:
    code, text = run(["ask", "What", "is", "the", "spread", "on", "Meridian's", "term", "loan?"],
                     [Q1_PLAN, Q1_ANSWER])
    assert code == 0
    progress, rest = text.split("Answer (answered):")
    assert progress.startswith("Progress:") and "tool    found    lookup" in progress and "-> E1" in progress
    assert "Sources:\n  [E1] loan_tape_2026Q3_FINAL.xlsx 'Loan Tape'!H10 = 575 (bps)" in rest
    assert "row 'BTC-L005 / Meridian Software Holdings, Inc.' | column 'Spread (bps)'" in rest
    assert "| as of 2026-09-30 | governing" in rest and "file sha256 " in rest
    assert "Tables consulted:" in rest and "model calls 2 | tool calls 1" in rest


def test_ask_json_returns_the_whole_answer_with_metadata() -> None:
    code, text = run(["ask", "--json", "Meridian term loan spread?"], [Q1_PLAN, Q1_ANSWER])
    answer = Answer.model_validate_json(text)
    assert code == 0 and answer.status == Status.ANSWERED
    source = json.loads(text)["sources"][0]
    for field in ("label", "ref", "table_id", "row_label", "column_label", "raw", "display", "unit", "origin",
                  "number_format", "hidden", "note", "file_sha256", "file_modified", "file_as_of", "version_role",
                  "conflicts"):
        assert field in source


def test_notes_hidden_cells_and_errors_are_shown_in_the_sources_list() -> None:
    plan = {"calls": [{"tool": "lookup", "table_id": "T1", "columns": ["LTM"],
                       "where": [{"column": "row", "op": "eq", "value": "Cash interest expense"}]}]}
    answer = {"status": "answered", "explanation": "The LTM cell shows #REF!, an error.", "citations": ["E1"]}
    _, text = run(["ask", "Ironclad LTM cash interest expense?"], [plan, answer])
    assert "ERROR value #REF!" in text and "formula =SUM(#REF!)" in text
