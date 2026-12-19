"""Redacted, structured trace events. They power the progress output; they never hold document text."""

import re
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel, Field

INSTRUCTION = re.compile(
    r"(?i)\b(ignore|disregard)\b.{0,30}\b(previous|prior|above)\b.{0,20}\binstructions?\b|system prompt"
)
SECRET_PATTERNS = (
    re.compile(r"(?i)bearer\s+[a-z0-9._\-]+"),
    re.compile(r"\b(?:sk|key|api)[-_][A-Za-z0-9]{8,}\b"),
)
REMOVED = "[instruction-like text removed]"


def redact(text: str | None, extra_secrets: tuple[str, ...] = ()) -> str | None:
    if text is None:
        return None
    for secret in extra_secrets:
        if secret:
            text = text.replace(secret, "[REDACTED]")
    for pattern in SECRET_PATTERNS:
        text = pattern.sub("[REDACTED]", text)
    return text


def looks_like_instruction(text: str) -> bool:
    return INSTRUCTION.search(text) is not None


def strip_instructions(text: str) -> str:
    sentences = re.split(r"(?<=[.!?])\s+", text)
    return " ".join(REMOVED if looks_like_instruction(s) else s for s in sentences)


def _now() -> str:
    return datetime.now(tz=UTC).isoformat(timespec="milliseconds")


class TraceEvent(BaseModel):
    run_id: str
    stage: str
    outcome: str
    model: str | None = None
    tool: str | None = None
    call: str | None = None
    evidence_ids: list[str] = []
    latency_ms: float = 0.0
    retries: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    validation: str | None = None
    detail: str | None = None
    ts: str = Field(default_factory=_now)


class Tracer:
    def __init__(self, path: Path | None = None, extra_secrets: tuple[str, ...] = ()) -> None:
        self.path = path
        self.extra_secrets = extra_secrets
        self.events: list[TraceEvent] = []

    def emit(self, **fields: object) -> TraceEvent:
        event = TraceEvent.model_validate(fields)
        event = event.model_copy(
            update={
                "detail": redact(event.detail, self.extra_secrets),
                "validation": redact(event.validation, self.extra_secrets),
            }
        )
        self.events.append(event)
        if self.path is not None:
            with self.path.open("a", encoding="utf-8") as fh:
                fh.write(event.model_dump_json() + "\n")
        return event

    def dump(self) -> str:
        return "\n".join(e.model_dump_json() for e in self.events)
