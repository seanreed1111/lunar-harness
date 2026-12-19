"""Find the tables inside each sheet, and give every cell its row, column, period and unit."""

import re
from datetime import date, datetime
from typing import Literal

from openpyxl.utils import column_index_from_string, get_column_letter
from openpyxl.utils.cell import range_boundaries
from pydantic import BaseModel

from xlqa.formulas import ErrorValue, Evaluator
from xlqa.schemas import CellRef, Unit, ValueOrigin
from xlqa.values import THOUSANDS_NOTE, display, infer_unit, parse_text_date, parse_text_number
from xlqa.workbook import RawCell, SheetData, WorkbookData

TOTAL_LABEL = re.compile(r"(?i)^\s*(grand\s+)?totals?\s*:?\s*$")
WIDE_MIN_PERIODS = 3


class Column(BaseModel):
    letter: str
    label: str
    period_end: date | None = None
    hidden: bool = False
    header_cell: str


class TableCell(BaseModel):
    ref: CellRef
    raw: str | float | bool | None
    formula: str | None
    value: float | str | bool | None
    number: float | None
    display: str
    unit: Unit | None
    scale: int
    origin: ValueOrigin
    number_format: str
    error: str | None = None
    unparsed: bool = False
    hidden: bool = False
    hidden_reason: str | None = None
    note: str | None = None
    note_author: str | None = None


class TableRow(BaseModel):
    row: int
    label: str
    kind: Literal["data", "total", "section"]
    hidden: bool
    cells: dict[str, TableCell]


class TableNote(BaseModel):
    ref: CellRef
    text: str


class Table(BaseModel):
    key: str
    file: str
    sheet: str
    sheet_hidden: bool
    title_lines: list[str]
    header_rows: list[int]
    columns: list[Column]
    rows: list[TableRow]
    notes: list[TableNote]
    layout: Literal["long", "wide"]
    thousands_note: bool

    @property
    def title(self) -> str:
        return " | ".join(self.title_lines) if self.title_lines else self.sheet

    def column(self, letter: str) -> Column:
        return next(c for c in self.columns if c.letter == letter)

    @property
    def data_rows(self) -> list[TableRow]:
        return [r for r in self.rows if r.kind == "data"]


def _raw_text(cell: RawCell | None) -> str | None:
    if cell is None or cell.formula is not None or not isinstance(cell.value, str):
        return None
    return cell.value.strip() or None


def _has_content(cell: RawCell | None) -> bool:
    return cell is not None and (cell.formula is not None or (cell.value is not None and cell.value != ""))


def _column_blocks(sheet: SheetData) -> list[tuple[int, int]]:
    used = sorted({column_index_from_string(c.ref.column) for c in sheet.cells.values() if _has_content(c)})
    blocks: list[tuple[int, int]] = []
    for idx in used:
        if blocks and idx == blocks[-1][1] + 1:
            blocks[-1] = (blocks[-1][0], idx)
        else:
            blocks.append((idx, idx))
    return blocks


def _merged_value(sheet: SheetData, letter: str, row: int) -> RawCell | None:
    col = column_index_from_string(letter)
    for rng in sheet.merged:
        min_col, min_row, max_col, max_row = range_boundaries(rng)
        if min_col is None or min_row is None or max_col is None or max_row is None:
            continue
        if min_col <= col <= max_col and min_row <= row <= max_row:
            return sheet.cells.get(f"{get_column_letter(min_col)}{min_row}")
    return sheet.cells.get(f"{letter}{row}")


def _as_date(value: object) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return None


def detect_tables(workbook: WorkbookData, evaluator: Evaluator) -> list[Table]:
    tables: list[Table] = []
    for sheet in workbook.sheets:
        for first, last in _column_blocks(sheet):
            table = _detect_in_block(workbook, sheet, first, last, evaluator)
            if table is not None:
                tables.append(table)
    return tables


def _detect_in_block(
    workbook: WorkbookData, sheet: SheetData, first: int, last: int, evaluator: Evaluator
) -> Table | None:
    letters = [get_column_letter(i) for i in range(first, last + 1)]

    def row_cells(r: int) -> list[RawCell]:
        found: list[RawCell] = []
        for L in letters:
            c = sheet.cells.get(f"{L}{r}")
            if c is not None and _has_content(c):
                found.append(c)
        return found

    rows_with_content = [r for r in range(1, sheet.max_row + 1) if row_cells(r)]
    header_row = next(
        (r for r in rows_with_content if len(row_cells(r)) >= 2 and all(_raw_text(c) for c in row_cells(r))),
        None,
    )
    if header_row is None:
        return None
    title_lines = [
        " ".join(display(c.value) for c in row_cells(r)) for r in rows_with_content if r < header_row
    ]
    header_rows = [header_row]
    for r in rows_with_content:
        if r <= header_row:
            continue
        if r == header_rows[-1] + 1 and not _has_content(sheet.cells.get(f"{letters[0]}{r}")):
            header_rows.append(r)
        else:
            break
    body = [r for r in rows_with_content if r > header_rows[-1]]
    multi = [r for r in body if len(row_cells(r)) >= 2]
    if not multi:
        return None
    last_data = multi[-1]
    thousands = any(THOUSANDS_NOTE.search(t) for t in title_lines)

    hidden_cols = set(sheet.hidden_columns)
    columns: list[Column] = []
    for L in letters:
        parts: list[str] = []
        period: date | None = None
        for r in header_rows:
            cell = _merged_value(sheet, L, r)
            if cell is None or not _has_content(cell):
                continue
            d = _as_date(cell.value)
            if d is not None:
                period = period or d
                parts.append(d.isoformat())
            else:
                parts.append(display(cell.value).strip())
        label = " ".join(p for p in parts if p) or L
        columns.append(Column(letter=L, label=label, period_end=period, hidden=L in hidden_cols,
                              header_cell=f"{L}{header_rows[0]}"))
    layout: Literal["long", "wide"] = (
        "wide" if sum(1 for c in columns if c.period_end is not None) >= WIDE_MIN_PERIODS else "long"
    )

    rows: list[TableRow] = []
    hidden_rows = set(sheet.hidden_rows)
    for r in body:
        if r > last_data:
            break
        cells_here = row_cells(r)
        cells: dict[str, TableCell] = {}
        for L in letters:
            raw = sheet.cells.get(f"{L}{r}")
            if raw is None or not _has_content(raw):
                continue
            cells[L] = _table_cell(raw, sheet, columns, L, thousands, hidden_rows, hidden_cols, evaluator)
        first_cell = cells.get(letters[0])
        label = first_cell.display.strip() if first_cell else ""
        if layout == "long" and len(letters) > 1:
            second = sheet.cells.get(f"{letters[1]}{r}")
            text = _raw_text(second)
            if text is not None and parse_text_number(text) is None:
                label = f"{label} / {text}" if label else text
        heads = [_raw_text(sheet.cells.get(f"{L}{r}")) or "" for L in letters[:2]]
        kind: Literal["data", "total", "section"]
        if any(TOTAL_LABEL.match(h) for h in heads):
            kind = "total"
        elif len(cells_here) < 2:
            kind = "section"
        else:
            kind = "data"
        rows.append(TableRow(row=r, label=label, kind=kind, hidden=r in hidden_rows or sheet.hidden, cells=cells))

    _flag_unparsed(rows, letters)
    notes = [
        TableNote(ref=row_cells(r)[0].ref, text=" ".join(display(c.value) for c in row_cells(r)))
        for r in body
        if r > last_data
    ]
    return Table(
        key=f"{workbook.file}|{sheet.name}|{letters[0]}{header_rows[0]}",
        file=workbook.file,
        sheet=sheet.name,
        sheet_hidden=sheet.hidden,
        title_lines=title_lines,
        header_rows=header_rows,
        columns=columns,
        rows=rows,
        notes=notes,
        layout=layout,
        thousands_note=thousands,
    )


def _table_cell(
    raw: RawCell,
    sheet: SheetData,
    columns: list[Column],
    letter: str,
    thousands: bool,
    hidden_rows: set[int],
    hidden_cols: set[str],
    evaluator: Evaluator,
) -> TableCell:
    resolved = evaluator.resolve(sheet.name, raw.ref.cell)
    value = resolved.value
    origin: ValueOrigin = resolved.origin
    header = next(c.label for c in columns if c.letter == letter)
    reasons = []
    if sheet.hidden:
        reasons.append("sheet hidden")
    if raw.ref.row in hidden_rows:
        reasons.append(f"row {raw.ref.row} hidden")
    if letter in hidden_cols:
        reasons.append(f"column {letter} hidden")
    stored: str | float | bool | None
    if raw.formula is not None:
        stored = raw.formula
    elif isinstance(raw.value, datetime):
        stored = raw.value.date().isoformat()
    else:
        stored = raw.value
    base = TableCell(
        ref=raw.ref,
        raw=stored,
        formula=raw.formula,
        value=None,
        number=None,
        display="",
        unit=None,
        scale=1,
        origin=origin,
        number_format=raw.number_format,
        hidden=bool(reasons),
        hidden_reason=", ".join(reasons) or None,
        note=raw.comment,
        note_author=raw.comment_author,
    )
    if isinstance(value, ErrorValue):
        return base.model_copy(update={"display": value.code, "origin": "error", "error": value.code})
    if isinstance(value, bool):
        return base.model_copy(update={"value": value, "display": display(value), "unit": "text"})
    d = _as_date(value)
    if d is None and isinstance(value, str):
        d = parse_text_date(value)
        if d is not None:
            origin = "parsed_text"
    if d is not None:
        shown = value if isinstance(value, str) else display(d, raw.number_format)
        return base.model_copy(update={"value": d.isoformat(), "display": shown, "unit": "date", "origin": origin})
    number: float | None = None
    shown = display(value, raw.number_format)
    if isinstance(value, str):
        number = parse_text_number(value)
        if number is None:
            return base.model_copy(update={"value": value, "display": value, "unit": "text"})
        origin = "parsed_text"
        shown = value
    elif isinstance(value, int | float):
        number = float(value)
    if number is None:
        return base.model_copy(update={"origin": "empty"})
    unit, scale = infer_unit(raw.number_format, header, thousands)
    return base.model_copy(
        update={"value": number * scale, "number": number, "display": shown, "unit": unit, "scale": scale,
                "origin": origin}
    )


def _flag_unparsed(rows: list[TableRow], letters: list[str]) -> None:
    """A text cell in a column that is otherwise numeric is flagged, never silently dropped."""
    data = [r for r in rows if r.kind == "data"]
    for L in letters:
        cells = [r.cells[L] for r in data if L in r.cells]
        numeric = sum(1 for c in cells if c.number is not None)
        text = [c for c in cells if c.unit == "text"]
        if numeric > len(text) and text:
            for row in data:
                cell = row.cells.get(L)
                if cell is not None and cell.unit == "text":
                    row.cells[L] = cell.model_copy(update={"unparsed": True})
