"""Load the supplied dataset from data/. Fail loudly on a malformed file."""

from __future__ import annotations

import csv
import os
from datetime import date
from decimal import Decimal
from functools import cache
from pathlib import Path

from pydantic import BaseModel, ConfigDict, ValidationError

from harness.schemas import SourceRef


class DataError(Exception):
    """A data file is missing or malformed."""


class ExposureRow(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    row_id: str
    cp_id: str
    as_of: date
    amount: Decimal
    unit: str


class CounterpartyRow(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    cp_id: str
    name: str
    desk: str


class PolicyPassage(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    source_id: str
    text: str


class Dataset(BaseModel):
    model_config = ConfigDict(frozen=True)
    exposures: list[ExposureRow]
    counterparties: list[CounterpartyRow]  # raw rows, duplicates kept
    snapshots: dict[str, str]  # as_of (YYYY-MM-DD) -> snapshot_id
    user_desks: dict[str, frozenset[str]]
    policies: list[PolicyPassage]
    sources: dict[str, SourceRef]  # source_id -> where it is in data/, word for word


class _CsvRow:
    """One CSV record, with the line it came from."""

    def __init__(self, values: dict[str, str], line: int, raw: str) -> None:
        self.values = values
        self.line = line
        self.raw = raw


def _read_csv(path: Path, columns: list[str]) -> list[_CsvRow]:
    if not path.is_file():
        raise DataError(f"missing file: {path.name}")
    lines = path.read_text(encoding="utf-8").splitlines()
    reader = csv.DictReader(lines)
    if reader.fieldnames != columns:
        raise DataError(f"{path.name}: expected columns {columns}, got {reader.fieldnames}")
    return [_CsvRow(values, reader.line_num, lines[reader.line_num - 1]) for values in reader]


def _read_policy(path: Path) -> tuple[PolicyPassage, SourceRef]:
    lines = path.read_text(encoding="utf-8").splitlines()
    body = [n for n, line in enumerate(lines, start=1) if line.strip() and not line.lstrip().startswith("#")]
    if not body:
        raise DataError(f"policies/{path.name}: no passage text")
    first, last = body[0], body[-1]
    passage = PolicyPassage(source_id=path.stem, text=" ".join(lines[n - 1].strip() for n in body))
    ref = SourceRef(
        source_id=path.stem,
        file=f"policies/{path.name}",
        line=first,
        end_line=last,
        quote="\n".join(lines[first - 1 : last]),
    )
    return passage, ref


def _add_source(sources: dict[str, SourceRef], ref: SourceRef) -> None:
    if ref.source_id in sources:
        raise DataError(f"duplicate source id: {ref.source_id} ({ref.file})")
    sources[ref.source_id] = ref


def _csv_ref(source_id: str, file: str, row: _CsvRow) -> SourceRef:
    return SourceRef(source_id=source_id, file=file, line=row.line, end_line=row.line, quote=row.raw)


def load_dataset(data_dir: Path) -> Dataset:
    sources: dict[str, SourceRef] = {}
    exposure_rows = _read_csv(data_dir / "exposures.csv", ["row_id", "cp_id", "as_of", "amount", "unit"])
    try:
        exposures = [ExposureRow.model_validate(r.values) for r in exposure_rows]
        counterparties = [
            CounterpartyRow.model_validate(r.values)
            for r in _read_csv(data_dir / "counterparty_map.csv", ["cp_id", "name", "desk"])
        ]
    except ValidationError as exc:
        raise DataError(f"invalid row: {exc.errors()[0]['msg']}") from exc
    for exposure, row in zip(exposures, exposure_rows, strict=True):
        _add_source(sources, _csv_ref(exposure.row_id, "exposures.csv", row))
    snapshots: dict[str, str] = {}
    for row in _read_csv(data_dir / "snapshots.csv", ["as_of", "snapshot_id"]):
        snapshots[row.values["as_of"]] = row.values["snapshot_id"]
        _add_source(sources, _csv_ref(row.values["snapshot_id"], "snapshots.csv", row))
    user_desks: dict[str, set[str]] = {}
    for row in _read_csv(data_dir / "user_desks.csv", ["user_id", "desk"]):
        user_desks.setdefault(row.values["user_id"], set()).add(row.values["desk"])
    policies: list[PolicyPassage] = []
    for path in sorted((data_dir / "policies").glob("*.md")):
        passage, ref = _read_policy(path)
        policies.append(passage)
        _add_source(sources, ref)
    return Dataset(
        exposures=exposures,
        counterparties=counterparties,
        snapshots=snapshots,
        user_desks={user: frozenset(desks) for user, desks in user_desks.items()},
        policies=policies,
        sources=sources,
    )


def default_data_dir() -> Path:
    override = os.environ.get("HARNESS_DATA_DIR")
    if override is not None and override != "":
        return Path(override)
    return Path(__file__).resolve().parents[2] / "data"


@cache
def get_dataset() -> Dataset:
    return load_dataset(default_data_dir())
