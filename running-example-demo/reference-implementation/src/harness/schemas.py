"""Every contract in the harness: request, tool calls, evidence, answers."""

from __future__ import annotations

from datetime import date
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class Status(StrEnum):
    ANSWERED = "answered"
    ABSENT = "absent"
    UNANSWERED = "unanswered"
    FAILED = "failed"


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=3, max_length=500)
    user_id: str = Field(pattern=r"^[a-z0-9_-]{1,32}$")


class LookupExposuresArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    counterparty: str = Field(min_length=1, max_length=80)
    as_of: date


class SearchPolicyArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=2, max_length=200)


class LookupExposuresCall(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tool: Literal["lookup_exposures"]
    args: LookupExposuresArgs


class SearchPolicyCall(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tool: Literal["search_policy"]
    args: SearchPolicyArgs


class NoToolCall(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tool: Literal["none"]
    reason: str = Field(max_length=300)


ToolCall = Annotated[
    LookupExposuresCall | SearchPolicyCall | NoToolCall,
    Field(discriminator="tool"),
]


class SourceRef(BaseModel):
    """Where a cited record lives in the supplied data, and what it says there, word for word."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    source_id: str
    file: str
    line: int = Field(ge=1)
    end_line: int = Field(ge=1)
    quote: str


class Evidence(BaseModel):
    source_id: str
    kind: Literal["exposure_row", "snapshot", "policy_passage"]
    text: str
    value_usd: float | None = None
    source: SourceRef | None = None


class ToolResult(BaseModel):
    tool: str
    finding: Literal["found", "absent", "no_data"]
    evidence: list[Evidence] = Field(default_factory=list)
    computed: dict[str, float | str] = Field(default_factory=dict)


class DraftAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["answered", "absent", "unanswered"]
    explanation: str = Field(min_length=1, max_length=1200)
    citations: list[str] = Field(default_factory=list, max_length=20)


class Answer(BaseModel):
    run_id: str
    status: Status
    explanation: str = ""
    value: float | None = None
    unit: str | None = None
    citations: list[str] = Field(default_factory=list)
    sources: list[SourceRef] = Field(default_factory=list)
    reason: str | None = None
