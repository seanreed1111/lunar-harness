"""Slice 4: find each table in its sheet and give every cell its row, column, period and unit."""

from datetime import date
from functools import cache
from pathlib import Path

from xlqa.formulas import Evaluator
from xlqa.tables import Table, TableCell, detect_tables
from xlqa.workbook import default_data_dir, load_workbook_file

IRONCLAD = "borrower_financials_ironclad_fabrication.xlsx"
TRACKER = "covenant_compliance_tracker.xlsx"
Q3 = "loan_tape_2026Q3_FINAL.xlsx"
Q2 = "loan_tape_2026Q2.xlsx"


@cache
def tables(name: str) -> tuple[Table, ...]:
    wb = load_workbook_file(default_data_dir() / name)
    return tuple(detect_tables(wb, Evaluator(wb)))


def table(name: str, sheet: str, index: int = 0) -> Table:
    return [t for t in tables(name) if t.sheet == sheet][index]


def cell(t: Table, row: int, letter: str) -> TableCell:
    return next(r for r in t.rows if r.row == row).cells[letter]


def test_title_block_is_skipped_and_the_header_found() -> None:
    t = table(Q3, "Loan Tape")
    assert t.key == f"{Q3}|Loan Tape|A5"
    assert t.header_rows == [5]
    assert t.title_lines[1] == "Loan Tape as of September 30, 2026"
    assert t.thousands_note and t.layout == "long"
    assert [c.label for c in t.columns][:3] == ["Loan ID", "Borrower", "Sector"]
    assert [r.row for r in t.data_rows] == list(range(6, 18))


def test_only_a_real_total_row_is_a_total() -> None:
    t = table(Q3, "Loan Tape")
    assert [(r.row, r.kind) for r in t.rows if r.kind != "data"] == [(18, "total")]
    for name, sheet in ((Q3, "Definitions"), (TRACKER, "Definitions")):
        # 'Total amount the fund has agreed...' and 'Total Net Leverage' are not totals rows.
        assert all(r.kind == "data" for r in table(name, sheet).rows)


def test_footnotes_are_notes_not_data() -> None:
    t = table(Q3, "Loan Tape")
    assert [n.ref.cell for n in t.notes] == ["A20", "A21"]
    assert t.notes[1].text.startswith("Internal Rating: see Definitions tab")


def test_two_tables_side_by_side_are_kept_apart() -> None:
    sector, rating = table(Q3, "Summary", 0), table(Q3, "Summary", 1)
    assert [c.letter for c in sector.columns] == ["A", "B", "C"]
    assert [c.letter for c in rating.columns] == ["E", "F", "G"]
    assert sector.title_lines == ["Exposure by Sector"] and rating.title_lines == ["Rating Distribution"]
    assert cell(sector, 7, "B").value == 85_500_000.0  # SUMIF evaluated, then scaled from $000


def test_merged_multi_row_headers_give_each_column_its_period() -> None:
    t = table(IRONCLAD, "Quarterly P&L")
    assert t.header_rows == [4, 5, 6] and t.layout == "wide"
    j = t.column("J")
    assert j.label == "FY2027 Q1 2026-09-30" and j.period_end == date(2026, 9, 30)
    assert t.column("C").label == "FY2025 Q2 2024-12-31"  # C4 is inside the merged B4:E4
    assert t.column("K").label == "LTM Sep-26" and t.column("K").period_end is None


def test_section_rows_and_row_labels_in_a_wide_table() -> None:
    t = table(IRONCLAD, "Quarterly P&L")
    kinds = {r.row: r.kind for r in t.rows}
    assert kinds[13] == "section" and kinds[21] == "section" and kinds[16] == "data"
    assert next(r for r in t.rows if r.row == 16).label == "Adjusted EBITDA"
    assert [n.ref.cell for n in t.notes] == ["A27"]


def test_thousands_from_the_title_and_formulas_evaluated() -> None:
    t = table(IRONCLAD, "Quarterly P&L")
    k16 = cell(t, 16, "K")
    assert (k16.number, k16.unit, k16.scale, k16.value) == (8950.0, "USD", 1000, 8_950_000.0)
    assert (k16.formula, k16.origin, k16.display) == ("=SUM(G16:J16)", "evaluated", "8,950")
    assert cell(t, 25, "J").unit == "ratio" and cell(t, 25, "J").display == "5.09x"


def test_an_error_cell_is_an_error() -> None:
    k19 = cell(table(IRONCLAD, "Quarterly P&L"), 19, "K")
    assert (k19.error, k19.display, k19.number, k19.value, k19.origin) == ("#REF!", "#REF!", None, None, "error")


def test_long_table_row_labels_and_units() -> None:
    t = table(Q3, "Loan Tape")
    row10 = next(r for r in t.rows if r.row == 10)
    assert row10.label == "BTC-L005 / Meridian Software Holdings, Inc."
    h10 = row10.cells["H"]
    assert (h10.value, h10.unit, h10.ref.label) == (575.0, "bps", f"{Q3} 'Loan Tape'!H10")
    assert cell(t, 6, "G").value == 85_000_000.0 and cell(t, 6, "G").scale == 1000
    assert cell(t, 6, "I").unit == "percent" and cell(t, 6, "J").value == "2029-06-30"


def test_text_in_a_numeric_column_is_flagged_not_dropped() -> None:
    h15 = cell(table(Q3, "Loan Tape"), 15, "H")
    assert (h15.unit, h15.number, h15.unparsed) == ("text", None, True)
    assert not cell(table(Q3, "Loan Tape"), 15, "B").unparsed


def test_numbers_and_dates_stored_as_text_are_parsed_and_marked() -> None:
    t = table(Q2, "Loan Tape")
    f9, j9, h14 = cell(t, 9, "F"), cell(t, 9, "J"), cell(t, 14, "H")
    assert (f9.raw, f9.value, f9.origin, f9.unit) == ("42,500", 42_500_000.0, "parsed_text", "USD")
    assert (j9.raw, j9.value, j9.origin) == ("11/30/2028", "2028-11-30", "parsed_text")
    assert (h14.unit, h14.value, h14.display) == ("percent", 0.065, "6.50%")


def test_hidden_cells_and_notes_are_kept_with_reasons() -> None:
    l13 = cell(table(Q3, "Loan Tape"), 13, "L")
    assert l13.hidden and l13.hidden_reason == "column L hidden"
    assert table(Q3, "Loan Tape").column("L").hidden
    h17 = cell(table(TRACKER, "Tracker"), 17, "H")
    assert h17.display == "BREACH" and h17.note is not None and "Default waived" in h17.note
    assert h17.note_author == "J. Alvarez"


def test_a_sheet_with_no_table_gives_none(tmp_path: Path) -> None:
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws["A1"] = "Just a title"
    ws["A3"] = "and a sentence"
    wb.save(tmp_path / "t.xlsx")
    data = load_workbook_file(tmp_path / "t.xlsx")
    assert detect_tables(data, Evaluator(data)) == []
