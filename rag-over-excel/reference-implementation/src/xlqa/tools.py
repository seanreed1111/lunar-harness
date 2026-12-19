"""Typed, read-only tools. All lookups, filters and arithmetic happen here, in code."""

import math
import re
from typing import Literal

from xlqa.index import Index, conflicts_for, normalize_name
from xlqa.schemas import AggregateCall, CellRef, Evidence, Excluded, Fact, Filter, LookupCall, ToolResult, Unit
from xlqa.tables import Column, Table, TableCell, TableRow
from xlqa.values import display, format_number, parse_text_number, unit_note

MAX_LOOKUP_ROWS = 25
EvidenceKind = Literal["cell", "note", "footnote", "header"]
ROW_COLUMN = "row"
FOOTNOTE_MARK = re.compile(r"\((\d+)\)")


class ToolError(Exception):
    """A tool call that cannot run as written. The message is sent back to the model to correct it."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


class Ledger:
    """Hands out evidence ids (E1, E2, ...) and fact ids (F1, ...). One cell gets one id per run."""

    def __init__(self) -> None:
        self.evidence: dict[str, Evidence] = {}
        self.facts: dict[str, Fact] = {}
        self._by_label: dict[str, str] = {}

    def next_fact_id(self) -> str:
        return f"F{len(self.facts) + 1}"

    def add_fact(self, fact: Fact) -> Fact:
        self.facts[fact.fact_id] = fact
        return fact

    def cell(self, index: Index, table_id: str, table: Table, row: TableRow | None, cell: TableCell,
             kind: EvidenceKind = "cell") -> Evidence:
        label = cell.ref.label
        if label in self._by_label:
            return self.evidence[self._by_label[label]]
        evidence_id = f"E{len(self.evidence) + 1}"
        info = index.file_info(table.file)
        column = _column_of(table, cell.ref.column)
        row_label = row.label if row is not None else None
        note = f" | note: {cell.note}" if cell.note is not None else ""
        hidden = f" | hidden ({cell.hidden_reason})" if cell.hidden else ""
        unit = unit_note(cell.unit, cell.scale, cell.number)
        where = f"row {row_label!r} | " if row_label is not None else ""
        text = f"{label} | {table.title} | {where}{column.label}: {cell.display}{unit}{hidden}{note}"
        ev = Evidence(
            evidence_id=evidence_id,
            kind=kind,
            ref=cell.ref,
            label=label,
            text=text,
            table_id=table_id,
            table_title=table.title,
            row_label=row_label,
            column_label=column.label,
            period_end=column.period_end,
            raw=cell.raw,
            formula=cell.formula,
            value=cell.value,
            display=cell.display,
            unit=cell.unit,
            scale=cell.scale,
            origin=cell.origin,
            number_format=cell.number_format,
            error=cell.error,
            hidden=cell.hidden,
            hidden_reason=cell.hidden_reason,
            note=cell.note,
            note_author=cell.note_author,
            file_sha256=info.sha256,
            file_modified=info.modified,
            file_as_of=info.as_of,
            version_role=info.version_role,
            conflicts=conflicts_for(index, table, cell.ref),
        )
        self.evidence[evidence_id] = ev
        self._by_label[label] = evidence_id
        return ev


def _column_of(table: Table, letter: str) -> Column:
    return next(c for c in table.columns if c.letter == letter)


def get_table(index: Index, table_id: str) -> Table:
    table = index.get(table_id)
    if table is None:
        valid = ", ".join(t.table_id for t in index.tables)
        raise ToolError("unknown_table", f"no table {table_id!r}; valid ids: {valid}")
    return table


def resolve_column(table: Table, name: str) -> Column:
    """Exact label or column letter first, then a unique label that contains the name."""
    wanted = name.strip().casefold()
    for col in table.columns:
        if col.label.casefold() == wanted or col.letter.casefold() == wanted:
            return col
    partial = [c for c in table.columns if wanted and wanted in c.label.casefold()]
    if len(partial) == 1:
        return partial[0]
    valid = "; ".join(f"{c.letter}: {c.label}" for c in table.columns)
    if partial:
        names = "; ".join(c.label for c in partial)
        raise ToolError("ambiguous_column", f"{name!r} matches several columns ({names}); valid: {valid}")
    raise ToolError("unknown_column", f"no column {name!r}; valid: {valid}, or 'row' for the row label")


def _cell_matches(row: TableRow, col: Column | None, flt: Filter) -> bool:
    if col is None:
        cell_text: str | None = row.label
        cell_number: float | None = None
    else:
        cell = row.cells.get(col.letter)
        cell_text = None if cell is None else str(cell.value if cell.unit == "date" else cell.display)
        cell_number = None if cell is None else cell.number
    targets = flt.value if isinstance(flt.value, list) else [flt.value]
    if flt.op in ("gt", "ge", "lt", "le"):
        target = targets[0]
        bound = target if isinstance(target, float | int) else parse_text_number(str(target))
        if bound is None:
            raise ToolError("bad_filter", f"{flt.op} needs a number, got {target!r}")
        if cell_number is None:
            return False
        return {"gt": cell_number > bound, "ge": cell_number >= bound,
                "lt": cell_number < bound, "le": cell_number <= bound}[flt.op]
    if flt.op in ("eq", "ne", "in"):
        if flt.op != "in" and len(targets) != 1:
            raise ToolError("bad_filter", f"{flt.op} takes one value")
        hit = any(_equal(cell_text, cell_number, t) for t in targets)
        return not hit if flt.op == "ne" else hit
    needle = normalize_name(str(targets[0]))
    return cell_text is not None and bool(needle) and needle in normalize_name(cell_text)


def _equal(text: str | None, number: float | None, target: str | float) -> bool:
    if isinstance(target, float | int) and not isinstance(target, bool):
        return number is not None and math.isclose(number, float(target), abs_tol=1e-9)
    as_number = parse_text_number(str(target))
    if as_number is not None and number is not None:
        return math.isclose(number, as_number, abs_tol=1e-9)
    return text is not None and normalize_name(text) == normalize_name(str(target)) != ""


def matching_rows(table: Table, where: list[Filter]) -> list[TableRow]:
    resolved = [(None if f.column.strip().lower() == ROW_COLUMN else resolve_column(table, f.column), f)
                for f in where]
    return [r for r in table.data_rows if all(_cell_matches(r, col, f) for col, f in resolved)]


def _attach_row_notes(index: Index, table_id: str, table: Table, row: TableRow, ledger: Ledger,
                      out: list[Evidence]) -> None:
    """Notes anywhere in a returned row, and footnotes its label points to, travel with it."""
    for cell in row.cells.values():
        if cell.note is not None:
            ev = ledger.cell(index, table_id, table, row, cell, kind="note")
            if ev not in out:
                out.append(ev)
    for mark in FOOTNOTE_MARK.findall(row.label):
        for note in table.notes:
            if note.text.startswith(f"({mark})"):
                note_cell = TableCell(ref=note.ref, raw=note.text, formula=None, value=note.text, number=None,
                                      display=note.text, unit="text", scale=1, origin="stored",
                                      number_format="General")
                ev = ledger.cell(index, table_id, table, None, note_cell, kind="footnote")
                if ev not in out:
                    out.append(ev)


def _header_evidence(index: Index, table_id: str, table: Table, where: list[Filter], ledger: Ledger) -> list[Evidence]:
    """For a filter that matched nothing, cite the header cells that were searched."""
    out: list[Evidence] = []
    for f in where:
        if f.column.strip().lower() == ROW_COLUMN:
            col = table.columns[0]
        else:
            col = resolve_column(table, f.column)
        header_cell = next(c for c in table.columns if c.letter == col.letter).header_cell
        row_no = int(re.sub(r"[A-Z]", "", header_cell))
        ref = CellRef(file=table.file, sheet=table.sheet, cell=header_cell, row=row_no, column=col.letter)
        cell = TableCell(ref=ref, raw=col.label, formula=None, value=col.label, number=None, display=col.label,
                         unit="text", scale=1, origin="stored", number_format="General", hidden=col.hidden)
        out.append(ledger.cell(index, table_id, table, None, cell, kind="header"))
    return out


def lookup(index: Index, call: LookupCall, ledger: Ledger) -> ToolResult:
    table = get_table(index, call.table_id)
    columns = [resolve_column(table, c) for c in call.columns]
    rows = matching_rows(table, call.where)
    if not rows:
        return ToolResult(tool="lookup", finding="no_match",
                          evidence=_header_evidence(index, call.table_id, table, call.where, ledger),
                          message=f"no rows in {call.table_id} match the filters")
    if len(rows) > MAX_LOOKUP_ROWS:
        raise ToolError("too_many_rows", f"{len(rows)} rows match; add a filter or use aggregate")
    evidence: list[Evidence] = []
    for row in rows:
        for col in columns:
            cell = row.cells.get(col.letter)
            if cell is None:
                continue
            ev = ledger.cell(index, call.table_id, table, row, cell)
            if ev not in evidence:
                evidence.append(ev)
        _attach_row_notes(index, call.table_id, table, row, ledger, evidence)
    return ToolResult(tool="lookup", finding="found", evidence=evidence,
                      message=f"{len(rows)} row(s) from {call.table_id}")


def aggregate(index: Index, call: AggregateCall, ledger: Ledger) -> ToolResult:
    table = get_table(index, call.table_id)
    if call.op != "count" and not call.columns:
        raise ToolError("bad_aggregate", f"{call.op} needs at least one column")
    if call.op == "wavg" and (call.weight is None or len(call.columns) != 1):
        raise ToolError("bad_aggregate", "wavg needs exactly one column and a weight column")
    columns = [resolve_column(table, c) for c in call.columns]
    weight_col = resolve_column(table, call.weight) if call.weight is not None else None
    rows = matching_rows(table, call.where)
    if not rows:
        return ToolResult(tool="aggregate", finding="no_match",
                          evidence=_header_evidence(index, call.table_id, table, call.where, ledger),
                          message=f"no rows in {call.table_id} match the filters")
    fact_id = ledger.next_fact_id()
    if call.op == "count":
        inputs = []
        for row in rows:
            first = row.cells.get(table.columns[0].letter)
            if first is not None:
                inputs.append(ledger.cell(index, call.table_id, table, row, first).evidence_id)
        fact = ledger.add_fact(Fact(fact_id=fact_id, op="count", value=float(len(rows)), unit="count",
                                    stored_value=float(len(rows)), text=f"count of rows = {len(rows)}",
                                    inputs=inputs))
        return _result(call, ledger, fact)

    included: list[tuple[TableCell, TableCell | None, TableRow]] = []
    excluded: list[Excluded] = []
    for row in rows:
        for col in columns:
            cell = row.cells.get(col.letter)
            if cell is None:
                continue
            w = row.cells.get(weight_col.letter) if weight_col else None
            reason = _exclusion(cell) or (_exclusion(w) if weight_col else None)
            if weight_col and w is None:
                reason = "weight cell is empty"
            ev = ledger.cell(index, call.table_id, table, row, cell)
            if reason is not None:
                excluded.append(Excluded(evidence_id=ev.evidence_id, reason=reason))
            else:
                if w is not None:
                    ledger.cell(index, call.table_id, table, row, w)
                included.append((cell, w, row))
    if not included:
        raise ToolError("no_numeric_values", "no numeric cells match; check the column and filters")
    units = {(c.unit, c.scale) for c, _, _ in included}
    if len(units) > 1:
        raise ToolError("mixed_units", f"cells have different units: {sorted(str(u) for u in units)}")
    unit, scale = units.pop()
    numbers = [c.number for c, _, _ in included if c.number is not None]
    inputs: list[str] = []
    for cell, w, row in included:
        inputs.append(ledger.cell(index, call.table_id, table, row, cell).evidence_id)
        if w is not None:
            inputs.append(ledger.cell(index, call.table_id, table, row, w).evidence_id)
    stored = _compute(call.op, numbers, [w.number or 0.0 for _, w, _ in included if w is not None])
    value = stored * scale
    label = " + ".join(c.label for c in columns)
    shown = _fact_display(stored, unit, scale)
    text = f"{call.op} of {label} over {len(included)} cell(s) = {shown}"
    if excluded:
        text += f"; excluded {len(excluded)} cell(s): " + "; ".join(f"{e.evidence_id} ({e.reason})" for e in excluded)
    check = _total_check(table, call, columns, stored)
    fact = ledger.add_fact(Fact(fact_id=fact_id, op=call.op, value=value, unit=unit, stored_value=stored,
                                scale=scale, text=text, inputs=inputs, excluded=excluded, check=check))
    return _result(call, ledger, fact)


def _result(call: AggregateCall, ledger: Ledger, fact: Fact) -> ToolResult:
    ids = list(dict.fromkeys(fact.inputs + [e.evidence_id for e in fact.excluded]))
    return ToolResult(tool="aggregate", finding="found", evidence=[ledger.evidence[i] for i in ids], facts=[fact],
                      message=fact.text)


def _exclusion(cell: TableCell | None) -> str | None:
    if cell is None:
        return None
    if cell.error is not None:
        return f"error {cell.error}"
    if cell.number is None:
        return f"not a number: {cell.display!r}"
    return None


def _compute(op: str, numbers: list[float], weights: list[float]) -> float:
    if op == "sum":
        return math.fsum(numbers)
    if op == "avg":
        return math.fsum(numbers) / len(numbers)
    if op == "min":
        return min(numbers)
    if op == "max":
        return max(numbers)
    total_w = math.fsum(weights)
    if total_w == 0:
        raise ToolError("bad_aggregate", "weights sum to zero")
    return math.fsum(n * w for n, w in zip(numbers, weights, strict=True)) / total_w


def _fact_display(stored: float, unit: Unit | None, scale: int) -> str:
    if unit == "USD" and scale == 1000:
        return f"{format_number(stored)} ($000) = {format_number(stored * 1000)} USD"
    if unit == "percent":
        return display(stored, "0.00%")
    if unit == "ratio":
        return f"{stored:.2f}x"
    suffix = {"USD": " USD", "bps": " bps"}.get(str(unit), "")
    return f"{format_number(stored)}{suffix}"


def _total_check(table: Table, call: AggregateCall, columns: list[Column], stored: float) -> str | None:
    if call.op != "sum" or call.where or len(columns) != 1:
        return None
    for row in table.rows:
        if row.kind != "total":
            continue
        cell = row.cells.get(columns[0].letter)
        if cell is None or cell.number is None:
            continue
        verdict = "matches" if math.isclose(cell.number, stored, abs_tol=1e-6) else "DIFFERS FROM"
        return f"{verdict} the total row {cell.ref.label} ({cell.display})"
    return None


def run_call(index: Index, call: LookupCall | AggregateCall, ledger: Ledger) -> ToolResult:
    if isinstance(call, LookupCall):
        return lookup(index, call, ledger)
    return aggregate(index, call, ledger)
