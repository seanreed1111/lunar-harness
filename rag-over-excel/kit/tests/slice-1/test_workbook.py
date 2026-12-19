"""Slice 1: the reader keeps every cell's exact address and its file's provenance."""

import hashlib
from pathlib import Path
from typing import Any

import pytest

from xlqa.tests.conftest import parse_label
from xlqa.workbook import WorkbookError, default_data_dir, list_workbook_files, load_workbook_file

Q3 = "loan_tape_2026Q3_FINAL.xlsx"


def test_default_data_dir_comes_from_env_or_the_repo(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("XLQA_DATA_DIR", str(tmp_path))
    assert default_data_dir() == tmp_path
    monkeypatch.setenv("XLQA_DATA_DIR", "")
    assert default_data_dir().name == "data" and (default_data_dir() / Q3).exists()


def test_only_workbooks_directly_in_the_folder_are_listed(tmp_path: Path) -> None:
    for name in ("b.xlsx", "a.xlsm", "notes.txt", "~$a.xlsx", "c.csv"):
        (tmp_path / name).write_bytes(b"x")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "d.xlsx").write_bytes(b"x")
    assert [p.name for p in list_workbook_files(tmp_path)] == ["a.xlsm", "b.xlsx"]
    assert list_workbook_files(tmp_path / "missing") == []


def test_a_corrupt_workbook_raises_an_error_that_names_it(tmp_path: Path) -> None:
    bad = tmp_path / "broken.xlsx"
    bad.write_bytes(b"this is not a zip file")
    with pytest.raises(WorkbookError, match="broken.xlsx"):
        load_workbook_file(bad)


def test_file_provenance_is_recorded(data_dir: Path) -> None:
    wb = load_workbook_file(data_dir / Q3)
    data = (data_dir / Q3).read_bytes()
    assert wb.file == Q3
    assert wb.sha256 == hashlib.sha256(data).hexdigest()
    assert wb.size_bytes == len(data)
    assert wb.modified.endswith("+00:00")
    assert [s.name for s in wb.sheets] == ["Loan Tape", "Summary", "Definitions", "Q2 working (do not use)"]


def test_cells_keep_their_exact_address_value_and_format(data_dir: Path) -> None:
    sheet = load_workbook_file(data_dir / Q3).sheet("Loan Tape")
    assert sheet is not None
    g6 = sheet.cells["G6"]
    assert (g6.ref.label, g6.value, g6.number_format) == (f"{Q3} 'Loan Tape'!G6", 85000, "#,##0;(#,##0)")
    assert sheet.cells["H15"].value == "S+700 (incl. 200 PIK)"
    assert "A4" not in sheet.cells  # empty cells are not recorded


def test_formulas_are_kept_and_missing_cached_values_stay_missing(data_dir: Path) -> None:
    sheet = load_workbook_file(data_dir / Q3).sheet("Loan Tape")
    assert sheet is not None
    g18 = sheet.cells["G18"]
    assert g18.formula == "=SUM(G6:G17)"
    assert g18.value is None and g18.cached is None  # written by a script: no cached value (H-4)


def test_hidden_parts_comments_and_merges_are_recorded(data_dir: Path) -> None:
    q3 = load_workbook_file(data_dir / Q3)
    tape, scratch = q3.sheet("Loan Tape"), q3.sheet("Q2 working (do not use)")
    assert tape is not None and scratch is not None
    assert tape.hidden_columns == ["L"] and not tape.hidden
    assert scratch.hidden
    tracker = load_workbook_file(data_dir / "covenant_compliance_tracker.xlsx").sheet("Tracker")
    assert tracker is not None
    h17 = tracker.cells["H17"]
    assert h17.comment is not None and h17.comment.startswith("Waiver & Amendment No. 3")
    assert h17.comment_author == "J. Alvarez"
    ironclad = load_workbook_file(data_dir / "borrower_financials_ironclad_fabrication.xlsx").sheet("Quarterly P&L")
    assert ironclad is not None
    assert {"B4:E4", "F4:I4"} <= set(ironclad.merged)


def test_every_cell_the_answer_key_cites_exists(data_dir: Path, answer_key: list[dict[str, Any]]) -> None:
    """The oracle comes first: each citation in the answer key must point at a real, non-empty cell."""
    books = {}
    labels = [label for case in answer_key for label in case["required_cells"]]
    assert len(labels) >= 30
    for label in labels:
        file, sheet_name, cell = parse_label(label)
        if file not in books:
            books[file] = load_workbook_file(data_dir / file)
        sheet = books[file].sheet(sheet_name)
        assert sheet is not None, label
        assert cell in sheet.cells, label
        assert sheet.cells[cell].ref.label == label
