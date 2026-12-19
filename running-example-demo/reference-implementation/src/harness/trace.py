"""Structured, redacted trace events: enough to diagnose one failure without leaking secrets."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

_SECRET_PATTERNS = [
    re.compile(r"(?i)bearer\s+[a-z0-9._\-]+"),
    re.compile(r"\b(?:sk|key|api)[-_][A-Za-z0-9]{8,}\b"),
]
_INSTRUCTION_LIKE = re.compile(
    r"(?i)\b(ignore|disregard)\b.{0,30}\b(previous|prior|above)\b.{0,20}\binstructions?\b|system prompt"
)


def redact(text: str | None, extra_secrets: tuple[str, ...] = ()) -> str | None:
    if text is None:
        return None
    for secret in extra_secrets:
        if secret:
            text = text.replace(secret, "[REDACTED]")
    for pattern in _SECRET_PATTERNS:
        text = pattern.sub("[REDACTED]", text)
    return text


def looks_like_instruction(text: str) -> bool:
    return bool(_INSTRUCTION_LIKE.search(text))


def strip_instructions(text: str) -> str:
    """Drop sentences that read like commands to the model. Partial defence only."""
    sentences = re.split(r"(?<=[.!?])\s+", text)
    kept = [s if not looks_like_instruction(s) else "[instruction-like text removed]" for s in sentences]
    return " ".join(kept)


class TraceEvent(BaseModel):
    run_id: str
    stage: str
    outcome: str
    model: str | None = None
    tool: str | None = None
    source_ids: list[str] = Field(default_factory=list)
    latency_ms: float = 0.0
    retries: int = 0
    validation: str | None = None
    detail: str | None = None
    ts: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


class Tracer:
    def __init__(self, path: Path | None = None, extra_secrets: tuple[str, ...] = ()) -> None:
        self.path = path
        self.extra_secrets = extra_secrets
        self.events: list[TraceEvent] = []

    def emit(self, **fields: Any) -> TraceEvent:
        event = TraceEvent(**fields)
        event.detail = redact(event.detail, self.extra_secrets)
        event.validation = redact(event.validation, self.extra_secrets)
        self.events.append(event)
        if self.path is not None:
            with self.path.open("a", encoding="utf-8") as fh:
                fh.write(event.model_dump_json() + "\n")
        return event

    def dump(self) -> str:
        return "\n".join(json.dumps(e.model_dump()) for e in self.events)
