"""Contracts: cell references, cited evidence with full provenance, tool calls and answers."""

import re
from datetime import date
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

PLAIN_SHEET = re.compile(r"^[A-Za-z_][A-Za-z0-9_.]*$")
CELL = re.compile(r"^([A-Z]{1,3})([1-9][0-9]*)$")

ValueOrigin = Literal["stored", "cached", "evaluated", "parsed_text", "error", "empty"]
Unit = Literal["USD", "bps", "percent", "ratio", "number", "count", "date", "text"]


def quote_sheet(name: str) -> str:
    """Quote a sheet name the way Excel does in a reference."""
    if PLAIN_SHEET.match(name):
        return name
    return "'" + name.replace("'", "''") + "'"


class Status(StrEnum):
    ANSWERED = "answered"
    NO_MATCH = "no_match"
    NOT_COVERED = "not_covered"
    FAILED = "failed"


class CellRef(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    file: str
    sheet: str
    cell: str
    row: int = Field(ge=1)
    column: str

    @model_validator(mode="after")
    def _cell_matches_row_and_column(self) -> Self:
        m = CELL.match(self.cell)
        if m is None or m.group(1) != self.column or int(m.group(2)) != self.row:
            raise ValueError(f"cell {self.cell!r} does not match column {self.column!r} and row {self.row}")
        return self

    @property
    def address(self) -> str:
        return f"{quote_sheet(self.sheet)}!{self.cell}"

    @property
    def label(self) -> str:
        return f"{self.file} {self.address}"


class Conflict(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    label: str
    display: str
    version_role: Literal["governing", "superseded"]


class Evidence(BaseModel):
    """One cell an answer can rest on, with everything a reviewer needs to check it."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    evidence_id: str
    kind: Literal["cell", "note", "footnote", "header"]
    ref: CellRef
    label: str
    text: str
    table_id: str | None = None
    table_title: str | None = None
    row_label: str | None = None
    column_label: str | None = None
    period_end: date | None = None
    raw: str | float | bool | None = None
    formula: str | None = None
    value: float | str | bool | None = None
    display: str = ""
    unit: Unit | None = None
    scale: int = 1
    origin: ValueOrigin = "stored"
    number_format: str = "General"
    error: str | None = None
    hidden: bool = False
    hidden_reason: str | None = None
    note: str | None = None
    note_author: str | None = None
    file_sha256: str = ""
    file_modified: str = ""
    file_as_of: date | None = None
    version_role: Literal["governing", "superseded"] = "governing"
    conflicts: list[Conflict] = []


class Excluded(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    evidence_id: str
    reason: str


class Fact(BaseModel):
    """A value computed by code from cited cells."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    fact_id: str
    op: Literal["sum", "count", "avg", "wavg", "min", "max"]
    value: float | None
    unit: Unit | None
    stored_value: float | None = None
    scale: int = 1
    text: str
    inputs: list[str] = []
    excluded: list[Excluded] = []
    check: str | None = None


class Filter(BaseModel):
    model_config = ConfigDict(extra="forbid")

    column: str = Field(min_length=1, max_length=80)
    op: Literal["eq", "ne", "in", "contains", "gt", "ge", "lt", "le"]
    value: str | float | list[str | float]


class LookupCall(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tool: Literal["lookup"]
    table_id: str = Field(min_length=1, max_length=20)
    columns: list[str] = Field(min_length=1, max_length=12)
    where: list[Filter] = Field(default=[], max_length=5)


class AggregateCall(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tool: Literal["aggregate"]
    table_id: str = Field(min_length=1, max_length=20)
    op: Literal["sum", "count", "avg", "wavg", "min", "max"]
    columns: list[str] = Field(default=[], max_length=12)
    weight: str | None = None
    where: list[Filter] = Field(default=[], max_length=5)


class NoToolCall(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tool: Literal["none"]
    reason: str = Field(min_length=1, max_length=300)


ToolCall = Annotated[LookupCall | AggregateCall | NoToolCall, Field(discriminator="tool")]


class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    calls: list[ToolCall] = Field(min_length=1, max_length=4)

    @model_validator(mode="after")
    def _none_stands_alone(self) -> Self:
        if len(self.calls) > 1 and any(isinstance(c, NoToolCall) for c in self.calls):
            raise ValueError("a 'none' call must be the only call")
        return self


class ToolResult(BaseModel):
    tool: str
    finding: Literal["found", "no_match"]
    evidence: list[Evidence] = []
    facts: list[Fact] = []
    message: str = ""


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=3, max_length=500)


class DraftAnswer(BaseModel):
    """What the model may say. It names evidence and fact ids only."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["answered", "no_match", "not_covered"]
    explanation: str = Field(min_length=1, max_length=1500)
    citations: list[str] = Field(default=[], max_length=40)


class TableSummary(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    table_id: str
    file: str
    sheet: str
    title: str


class RunMetadata(BaseModel):
    run_id: str
    started_at: str
    model: str | None = None
    index_id: str = ""
    files_indexed: int = 0
    model_calls: int = 0
    tool_calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    latency_ms: float = 0.0


class Answer(BaseModel):
    """What the system returns. Sources are filled in by code, never by the model."""

    status: Status
    explanation: str = ""
    citations: list[str] = []
    facts: list[Fact] = []
    sources: list[Evidence] = []
    consulted: list[TableSummary] = []
    reason: str | None = None
    metadata: RunMetadata
