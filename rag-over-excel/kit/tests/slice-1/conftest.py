"""Shared fixtures: the sample workbooks, the index built from them, and the answer key."""

import json
from pathlib import Path
from typing import Any

import pytest

from xlqa.workbook import default_data_dir

LABEL_SHEET_QUOTED = "'"


def parse_label(label: str) -> tuple[str, str, str]:
    """"loan_tape.xlsx 'Loan Tape'!H10" -> ("loan_tape.xlsx", "Loan Tape", "H10")."""
    file, address = label.split(" ", 1)
    sheet, cell = address.rsplit("!", 1)
    if sheet.startswith(LABEL_SHEET_QUOTED):
        sheet = sheet[1:-1].replace("''", "'")
    return file, sheet, cell


@pytest.fixture(scope="session")
def data_dir() -> Path:
    return default_data_dir()


@pytest.fixture(scope="session")
def answer_key(data_dir: Path) -> list[dict[str, Any]]:
    return json.loads((data_dir / "answer_key.json").read_text(encoding="utf-8"))["cases"]
