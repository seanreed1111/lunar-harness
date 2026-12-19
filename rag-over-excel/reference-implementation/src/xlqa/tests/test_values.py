"""Slice 3: what a cell shows, and what its number means (unit and scale)."""

from datetime import date, datetime

import pytest

from xlqa.formulas import ErrorValue, Scalar
from xlqa.values import display, format_number, infer_unit, parse_text_date, parse_text_number, unit_note

THOUSANDS = "#,##0;(#,##0)"


@pytest.mark.parametrize(
    ("value", "fmt", "shown"),
    [
        (85000, THOUSANDS, "85,000"),
        (-1230, THOUSANDS, "(1,230)"),
        (50_120_000, "$#,##0;($#,##0)", "$50,120,000"),
        (5.094972, '0.00"x"', "5.09x"),
        (-0.0715789, "0.0%", "-7.2%"),
        (0.065, "0.00%", "6.50%"),
        (575, "General", "575"),
        (0.25, "General", "0.25"),
        (datetime(2029, 6, 30), "mm/dd/yyyy", "06/30/2029"),
        (datetime(2026, 9, 30), "mmm-yy", "Sep-26"),
        (date(2026, 9, 30), "yyyy-mm-dd", "2026-09-30"),
        (ErrorValue(code="#REF!"), THOUSANDS, "#REF!"),
        (None, THOUSANDS, ""),
        ("S+700 (incl. 200 PIK)", "General", "S+700 (incl. 200 PIK)"),
        (True, "General", "TRUE"),
    ],
)
def test_display_matches_excel(value: Scalar | date, fmt: str, shown: str) -> None:
    assert display(value, fmt) == shown


@pytest.mark.parametrize(
    ("text", "number"),
    [("42,500", 42500.0), ("(1,230)", -1230.0), ("-7", -7.0), ("$1,250", 1250.0), ("6.5%", 0.065), ("0.75", 0.75)],
)
def test_numbers_stored_as_text_are_parsed(text: str, number: float) -> None:
    assert parse_text_number(text) == pytest.approx(number)


@pytest.mark.parametrize("text", ["S+700 (incl. 200 PIK)", "n/a", "2024-Q3", "(42", "1,2,3", "", "Q3 2026"])
def test_text_that_is_not_a_number_stays_text(text: str) -> None:
    assert parse_text_number(text) is None


def test_dates_stored_as_text() -> None:
    assert parse_text_date("6/30/2029") == date(2029, 6, 30)
    assert parse_text_date("2026-09-30") == date(2026, 9, 30)
    assert parse_text_date("13/45/2029") is None
    assert parse_text_date("2026-Q3") is None


@pytest.mark.parametrize(
    ("fmt", "header", "note", "unit"),
    [
        ('0.00"x"', "Actual", False, ("ratio", 1)),
        ("0.0%", "Cushion", False, ("percent", 1)),
        ("0.00%", "Spread (%)", True, ("percent", 1)),
        ("General", "Spread (bps)", True, ("bps", 1)),
        ("General", "Commitment ($000)", False, ("USD", 1000)),
        (THOUSANDS, "FY2027 Q1 2026-09-30", True, ("USD", 1000)),
        ("General", "Internal Rating", True, ("number", 1)),
        ("$#,##0;($#,##0)", "Revenue", False, ("USD", 1)),
        (THOUSANDS, "Threshold", False, ("number", 1)),
    ],
)
def test_unit_rules_apply_in_order(fmt: str, header: str, note: bool, unit: tuple[str, int]) -> None:
    assert infer_unit(fmt, header, note) == unit


def test_unit_notes_spell_out_the_base_value() -> None:
    assert unit_note("USD", 1000, 42500.0) == " ($000; = 42,500,000 USD)"
    assert unit_note("percent", 1, 0.065) == " (percent; = 650 bps)"
    assert unit_note("bps", 1, 575.0) == " (bps)"
    assert unit_note(None, 1, None) == ""
    assert format_number(646.0774) == "646.08" and format_number(85500.0) == "85,500"
