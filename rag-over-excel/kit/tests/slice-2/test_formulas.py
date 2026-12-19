"""Slice 2: formula values. The expected numbers come from generate_sample_data.py, not from Excel."""

import math
from pathlib import Path

import pytest

from xlqa.formulas import ErrorValue, Evaluator, UnsupportedFormula, tokenize
from xlqa.schemas import CellRef
from xlqa.workbook import RawCell, SheetData, StoredValue, WorkbookData, load_workbook_file

IRONCLAD = "borrower_financials_ironclad_fabrication.xlsx"
TRACKER = "covenant_compliance_tracker.xlsx"
Q3 = "loan_tape_2026Q3_FINAL.xlsx"


def evaluator(data_dir: Path, name: str) -> Evaluator:
    return Evaluator(load_workbook_file(data_dir / name))


def book(cells: dict[str, tuple[StoredValue, str | None, StoredValue]]) -> WorkbookData:
    """A one-sheet workbook from {cell: (value, formula, cached)}."""
    raw = {}
    for coord, (value, formula, cached) in cells.items():
        ref = CellRef(file="t.xlsx", sheet="S", cell=coord, row=int(coord[1:]), column=coord[0])
        raw[coord] = RawCell(ref=ref, value=value, formula=formula, cached=cached)
    sheet = SheetData(name="S", hidden=False, max_row=9, max_column=3, cells=raw, merged=[], hidden_rows=[],
                      hidden_columns=[])
    return WorkbookData(file="t.xlsx", sha256="0" * 64, size_bytes=0, modified="", sheets=[sheet])


def test_tokenizer_tells_functions_from_references() -> None:
    kinds = [k for k, _ in tokenize("=LOG10(A1)+'Loan Tape'!$G$6:$G$17")]
    assert kinds == ["func", "op", "ref", "op", "op", "ref"]


def test_ironclad_ltm_and_leverage_are_evaluated(data_dir: Path) -> None:
    ev = evaluator(data_dir, IRONCLAD)
    k16 = ev.resolve("Quarterly P&L", "K16")
    assert (k16.value, k16.origin) == (8950.0, "evaluated")
    j25, i25 = ev.value("Quarterly P&L", "J25"), ev.value("Quarterly P&L", "I25")
    assert isinstance(j25, float) and math.isclose(j25, 45600 / 8950)
    assert isinstance(i25, float) and math.isclose(i25, 47740 / 10200)


def test_a_ref_error_is_an_error_value_not_zero(data_dir: Path) -> None:
    k19 = evaluator(data_dir, IRONCLAD).resolve("Quarterly P&L", "K19")
    assert k19.value == ErrorValue(code="#REF!") and k19.origin == "error"


def test_covenant_cushion_and_status_formulas(data_dir: Path) -> None:
    ev = evaluator(data_dir, TRACKER)
    g17 = ev.value("Tracker", "G17")
    assert isinstance(g17, float) and math.isclose(g17, (4.75 - 5.09) / 4.75)
    assert [ev.value("Tracker", c) for c in ("H13", "H17", "H19", "H20")] == ["PASS", "BREACH", "BREACH", "WATCH"]


def test_totals_and_cross_sheet_sumif_countif(data_dir: Path) -> None:
    ev = evaluator(data_dir, Q3)
    assert ev.value("Loan Tape", "G18") == 505000.0
    assert ev.value("Loan Tape", "F18") == 537500.0
    assert ev.value("Summary", "A7") == "Industrials" and ev.value("Summary", "B7") == 85500.0
    assert ev.value("Summary", "F7") == 2.0  # COUNTIF of rating 5
    c7 = ev.value("Summary", "C7")
    assert isinstance(c7, float) and math.isclose(c7, 85500 / 505000)


def test_northwind_leverage_in_whole_dollars(data_dir: Path) -> None:
    ev = evaluator(data_dir, "borrower_financials_northwind_cold_chain.xlsx")
    assert ev.value("Financials", "H8") == 17_970_000.0
    i8 = ev.value("Financials", "I8")
    assert isinstance(i8, float) and math.isclose(i8, (87_400_000 - 2_250_000) / 17_970_000)


def test_a_cached_value_wins_over_evaluation() -> None:
    ev = Evaluator(book({"A1": (2, None, None), "A2": (None, "=A1*10", 99)}))
    assert ev.resolve("S", "A2").value == 99 and ev.resolve("S", "A2").origin == "cached"


def test_a_cached_error_string_is_an_error() -> None:
    ev = Evaluator(book({"A1": (None, "=1/0", "#DIV/0!")}))
    assert ev.resolve("S", "A1").value == ErrorValue(code="#DIV/0!")


def test_arithmetic_errors_and_text() -> None:
    ev = Evaluator(book({
        "A1": (0, None, None),
        "A2": (None, "=5/A1", None),
        "A3": (None, "=Missing!A1", None),
        "A4": (None, '=IF("abc"="ABC","same","different")', None),
        "A5": (None, "=A2+1", None),
        "A6": (None, "=-(2+3)*2", None),
    }))
    assert ev.value("S", "A2") == ErrorValue(code="#DIV/0!")
    assert ev.value("S", "A3") == ErrorValue(code="#REF!")
    assert ev.value("S", "A4") == "same"
    assert ev.value("S", "A5") == ErrorValue(code="#DIV/0!")  # errors propagate
    assert ev.value("S", "A6") == -10.0


def test_unsupported_functions_and_cycles_raise() -> None:
    with pytest.raises(UnsupportedFormula, match="VLOOKUP"):
        Evaluator(book({"A1": (None, "=VLOOKUP(1,B1:C2,2)", None)})).value("S", "A1")
    with pytest.raises(UnsupportedFormula, match="circular"):
        Evaluator(book({"A1": (None, "=A2", None), "A2": (None, "=A1", None)})).value("S", "A1")
    with pytest.raises(UnsupportedFormula):
        Evaluator(book({"A1": (None, '=SUMIF(B1:B2,">5")', None)})).value("S", "A1")
