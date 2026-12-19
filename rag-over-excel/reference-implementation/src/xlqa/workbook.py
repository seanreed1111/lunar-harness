"""Read workbooks into plain records. Every cell keeps its exact address and file provenance."""

import hashlib
import os
import zipfile
from datetime import UTC, datetime
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from openpyxl.utils.exceptions import InvalidFileException
from pydantic import BaseModel, ConfigDict

from xlqa.schemas import CellRef

WORKBOOK_SUFFIXES = (".xlsx", ".xlsm")
StoredValue = str | int | float | bool | datetime | None


class WorkbookError(Exception):
    """A workbook could not be read. The message always names the file."""


class RawCell(BaseModel):
    model_config = ConfigDict(frozen=True)

    ref: CellRef
    value: StoredValue = None
    formula: str | None = None
    cached: StoredValue = None
    number_format: str = "General"
    comment: str | None = None
    comment_author: str | None = None


class SheetData(BaseModel):
    name: str
    hidden: bool
    max_row: int
    max_column: int
    cells: dict[str, RawCell]
    merged: list[str]
    hidden_rows: list[int]
    hidden_columns: list[str]


class WorkbookData(BaseModel):
    file: str
    sha256: str
    size_bytes: int
    modified: str
    sheets: list[SheetData]

    def sheet(self, name: str) -> SheetData | None:
        return next((s for s in self.sheets if s.name == name), None)


def default_data_dir() -> Path:
    env = os.environ.get("XLQA_DATA_DIR", "")
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[2] / "data"


def list_workbook_files(folder: Path) -> list[Path]:
    if not folder.is_dir():
        return []
    return sorted(
        p
        for p in folder.iterdir()
        if p.is_file() and p.suffix.lower() in WORKBOOK_SUFFIXES and not p.name.startswith("~$")
    )


def _stored(value: object) -> StoredValue:
    if value is None or isinstance(value, str | int | float | bool | datetime):
        return value
    return str(value)


def load_workbook_file(path: Path) -> WorkbookData:
    name = path.name
    try:
        data = path.read_bytes()
        wb_formulas = load_workbook(path, data_only=False)
        wb_values = load_workbook(path, data_only=True)
    except (InvalidFileException, zipfile.BadZipFile, KeyError, OSError, ValueError) as exc:
        raise WorkbookError(f"cannot read {name}: {type(exc).__name__}: {exc}") from exc

    modified = datetime.fromtimestamp(path.stat().st_mtime, tz=UTC).isoformat(timespec="seconds")
    sheets: list[SheetData] = []
    for ws in wb_formulas.worksheets:
        ws_values = wb_values[ws.title]
        hidden_columns: set[str] = set()
        for key, dim in ws.column_dimensions.items():
            if dim.hidden:
                lo = dim.min or 0
                hi = dim.max or 0
                if lo and hi:
                    hidden_columns.update(get_column_letter(i) for i in range(lo, hi + 1))
                else:
                    hidden_columns.add(key)
        hidden_rows = sorted(r for r, dim in ws.row_dimensions.items() if dim.hidden)
        cells: dict[str, RawCell] = {}
        for row in ws.iter_rows():
            for c in row:
                raw = c.value
                comment = c.comment
                if (raw is None or raw == "") and comment is None:
                    continue
                coord = c.coordinate
                ref = CellRef(file=name, sheet=ws.title, cell=coord, row=c.row, column=c.column_letter)
                formula = raw if isinstance(raw, str) and raw.startswith("=") else None
                cells[coord] = RawCell(
                    ref=ref,
                    value=None if formula is not None or raw == "" else _stored(raw),
                    formula=formula,
                    cached=_stored(ws_values[coord].value) if formula is not None else None,
                    number_format=c.number_format or "General",
                    comment=comment.text if comment is not None else None,
                    comment_author=comment.author if comment is not None else None,
                )
        sheets.append(
            SheetData(
                name=ws.title,
                hidden=ws.sheet_state != "visible",
                max_row=ws.max_row,
                max_column=ws.max_column,
                cells=cells,
                merged=[str(r) for r in ws.merged_cells.ranges],
                hidden_rows=hidden_rows,
                hidden_columns=sorted(hidden_columns),
            )
        )
    return WorkbookData(
        file=name,
        sha256=hashlib.sha256(data).hexdigest(),
        size_bytes=len(data),
        modified=modified,
        sheets=sheets,
    )
