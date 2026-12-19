"""Index a folder: file provenance, versions, the hidden-sheet policy, table ids and the catalog."""

import hashlib
import re
from datetime import UTC, date, datetime
from functools import cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel
from rank_bm25 import BM25Okapi

from xlqa.formulas import Evaluator
from xlqa.schemas import CellRef, Conflict, TableSummary
from xlqa.tables import Table, detect_tables
from xlqa.workbook import WorkbookError, default_data_dir, list_workbook_files, load_workbook_file

VERSION_MARKER = re.compile(r"(?i)[_\- ](final|draft|v\d+|copy)\b")
AS_OF = re.compile(r"(?i)\bas of\s+([A-Z][a-z]+ \d{1,2}, \d{4})")
SCRATCH_SHEET = re.compile(r"(?i)do not use|scratch|working|\bold\b|backup|draft")
LEGAL_SUFFIX = re.compile(r"\b(inc|llc|lp|llp|ltd|corp|corporation|co|company|plc)\b")
CATALOG_ROW_LABELS = 25
CATALOG_MAX_DISTINCT = 12


class FileInfo(BaseModel):
    file: str
    sha256: str
    size_bytes: int
    modified: str
    as_of: date | None
    family: str
    marker: str | None
    version_role: Literal["governing", "superseded"]
    sheets: int


class Skipped(BaseModel):
    file: str
    sheet: str | None
    reason: str


class IndexedTable(BaseModel):
    table_id: str
    table: Table


class Index(BaseModel):
    index_id: str
    built_at: str
    data_dir: str
    files: list[FileInfo]
    tables: list[IndexedTable]
    skipped: list[Skipped]

    def file_info(self, name: str) -> FileInfo:
        return next(f for f in self.files if f.file == name)

    def get(self, table_id: str) -> Table | None:
        return next((t.table for t in self.tables if t.table_id == table_id), None)

    def table_id_for_key(self, key: str) -> str | None:
        return next((t.table_id for t in self.tables if t.table.key == key), None)

    def governing(self) -> list[IndexedTable]:
        return [t for t in self.tables if self.file_info(t.table.file).version_role == "governing"]


class IndexReport(BaseModel):
    index_id: str
    data_dir: str
    files: int
    sheets: int
    tables: int
    rows: int
    superseded_files: list[str]
    skipped: list[Skipped]


def family_of(file_name: str) -> tuple[str, str | None]:
    """'loan_tape_2026Q3_FINAL.xlsx' -> ('loan_tape_2026q3', 'final')."""
    stem = Path(file_name).stem
    m = VERSION_MARKER.search(stem)
    marker = str(m.group(1)).lower() if m else None
    family = VERSION_MARKER.sub("", stem).lower()
    return family, marker


def normalize_name(text: str) -> str:
    """Case, punctuation and legal suffixes removed: 'Ironclad Fabrication, Inc.' -> 'ironclad fabrication'."""
    lowered = re.sub(r"[^a-z0-9 ]+", " ", text.lower())
    return " ".join(LEGAL_SUFFIX.sub(" ", lowered).split())


def _as_of(tables: list[Table]) -> date | None:
    for t in tables:
        for line in t.title_lines:
            m = AS_OF.search(line)
            if m:
                return datetime.strptime(m.group(1), "%B %d, %Y").date()
    return None


def build_index(data_dir: Path) -> Index:
    files: list[FileInfo] = []
    tables: list[Table] = []
    skipped: list[Skipped] = []
    for path in list_workbook_files(data_dir):
        try:
            wb = load_workbook_file(path)
        except WorkbookError as exc:
            skipped.append(Skipped(file=path.name, sheet=None, reason=str(exc)))
            continue
        found = detect_tables(wb, Evaluator(wb))
        kept: list[Table] = []
        for sheet in wb.sheets:
            sheet_tables = [t for t in found if t.sheet == sheet.name]
            if sheet.hidden and SCRATCH_SHEET.search(sheet.name):
                skipped.append(Skipped(file=wb.file, sheet=sheet.name, reason="hidden scratch sheet"))
                continue
            if not sheet_tables:
                skipped.append(Skipped(file=wb.file, sheet=sheet.name, reason="no table found"))
                continue
            kept.extend(sheet_tables)
        family, marker = family_of(wb.file)
        files.append(
            FileInfo(file=wb.file, sha256=wb.sha256, size_bytes=wb.size_bytes, modified=wb.modified,
                     as_of=_as_of(kept), family=family, marker=marker, version_role="governing",
                     sheets=len(wb.sheets))
        )
        tables.extend(kept)
    files = _assign_versions(files)
    indexed = [IndexedTable(table_id=f"T{i}", table=t) for i, t in enumerate(tables, start=1)]
    digest = hashlib.sha256("".join(sorted(f.sha256 for f in files)).encode()).hexdigest()[:12]
    return Index(index_id=digest, built_at=datetime.now(tz=UTC).isoformat(timespec="seconds"),
                 data_dir=str(data_dir), files=files, tables=indexed, skipped=skipped)


def _assign_versions(files: list[FileInfo]) -> list[FileInfo]:
    """In each family, a FINAL file governs; otherwise the most recently modified; ties by name."""
    out: list[FileInfo] = []
    families: dict[str, list[FileInfo]] = {}
    for f in files:
        families.setdefault(f.family, []).append(f)
    winners: set[str] = set()
    for members in families.values():
        finals = [f for f in members if f.marker == "final"]
        pool = finals or members
        winner = sorted(pool, key=lambda f: (f.modified, f.file))[-1]
        winners.add(winner.file)
    for f in files:
        role: Literal["governing", "superseded"] = "governing" if f.file in winners else "superseded"
        out.append(f.model_copy(update={"version_role": role}))
    return out


@cache
def get_index() -> Index:
    return build_index(default_data_dir())


def report(index: Index) -> IndexReport:
    return IndexReport(
        index_id=index.index_id,
        data_dir=index.data_dir,
        files=len(index.files),
        sheets=sum(f.sheets for f in index.files),
        tables=len(index.tables),
        rows=sum(len(t.table.data_rows) for t in index.tables),
        superseded_files=[f.file for f in index.files if f.version_role == "superseded"],
        skipped=index.skipped,
    )


def conflicts_for(index: Index, table: Table, ref: CellRef) -> list[Conflict]:
    """The same cell in superseded files of the same family, when it shows something different."""
    info = index.file_info(table.file)
    if info.version_role != "governing":
        return []
    out: list[Conflict] = []
    for other in index.tables:
        o = other.table
        o_info = index.file_info(o.file)
        if o_info.family != info.family or o_info.version_role != "superseded":
            continue
        if o.sheet != table.sheet or o.header_rows != table.header_rows:
            continue
        mine = _display_at(table, ref.cell)
        theirs = _display_at(o, ref.cell)
        if theirs is not None and theirs != mine:
            label = CellRef(file=o.file, sheet=o.sheet, cell=ref.cell, row=ref.row, column=ref.column).label
            out.append(Conflict(label=label, display=theirs, version_role="superseded"))
    return out


def _display_at(table: Table, cell: str) -> str | None:
    for row in table.rows:
        for c in row.cells.values():
            if c.ref.cell == cell:
                return c.display
    return None


def tokens(text: str) -> list[str]:
    """Lowercase words and numbers, with a plural 's' folded away ('loans' -> 'loan')."""
    out: list[str] = []
    for t in re.findall(r"[a-z0-9]+", text.lower()):
        word = str(t)
        out.append(word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith("ss") else word)
    return out


def card_text(index: Index, table_id: str) -> str:
    """The table description the model sees when it plans."""
    table = index.get(table_id)
    if table is None:
        raise KeyError(table_id)
    info = index.file_info(table.file)
    lines = [f"[{table_id}] {table.file} / sheet {table.sheet!r} ({table.layout} table)"]
    lines.append(f"  title: {table.title}")
    if info.as_of is not None:
        lines.append(f"  as of: {info.as_of.isoformat()}")
    cols = []
    for col in table.columns:
        units = sorted({str(r.cells[col.letter].unit) for r in table.data_rows
                        if col.letter in r.cells and r.cells[col.letter].unit is not None})
        tag = f" [{'/'.join(units)}]" if units else ""
        cols.append(f"{col.letter}: {col.label}{tag}{' (hidden)' if col.hidden else ''}")
    lines.append("  columns: " + "; ".join(cols))
    labels = [r.label for r in table.data_rows][:CATALOG_ROW_LABELS]
    lines.append("  row labels: " + "; ".join(labels))
    for col in table.columns:
        values = [r.cells[col.letter].display for r in table.data_rows
                  if col.letter in r.cells and r.cells[col.letter].unit == "text"]
        distinct = sorted(set(values))
        if 1 < len(distinct) <= CATALOG_MAX_DISTINCT and len(distinct) < len(values):
            lines.append(f"  values of {col.letter} ({col.label}): " + "; ".join(distinct))
    for note in table.notes:
        lines.append(f"  note: {note.text}")
    return "\n".join(lines)


def catalog(index: Index, question: str, k: int = 8) -> list[str]:
    """Table ids of the governing tables that best match the question, best first (ties by id order)."""
    candidates = index.governing()
    if not candidates:
        return []
    corpus = [tokens(card_text(index, t.table_id)) for t in candidates]
    scores = BM25Okapi(corpus).get_scores(tokens(question))
    ranked = sorted(range(len(candidates)), key=lambda i: (-float(scores[i]), i))
    return [candidates[i].table_id for i in ranked[:k]]


def summary(index: Index, table_id: str) -> TableSummary:
    table = index.get(table_id)
    if table is None:
        raise KeyError(table_id)
    return TableSummary(table_id=table_id, file=table.file, sheet=table.sheet, title=table.title)
