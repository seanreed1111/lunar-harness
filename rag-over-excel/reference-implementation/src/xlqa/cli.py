"""Command line: `xlqa index` and `xlqa ask <question>`. Prints progress, the answer and a sources list."""

import asyncio
import os
import sys
from collections.abc import Callable
from pathlib import Path
from typing import TextIO

from pydantic import SecretStr

from xlqa.harness import RunOutcome, ask
from xlqa.index import build_index, report
from xlqa.model_client import ChatModel, MistralClient, ModelConfig
from xlqa.schemas import Answer, Evidence
from xlqa.trace import TraceEvent, Tracer
from xlqa.values import unit_note
from xlqa.workbook import default_data_dir

USAGE = """usage:
  xlqa index                 build the index and report what was indexed
  xlqa ask <question ...>    answer a question with cell-level sources
  xlqa ask --json <question> print the full answer, with all source metadata, as JSON"""


def format_event(e: TraceEvent) -> str:
    parts = [f"  > {e.stage:7} {e.outcome:8}"]
    if e.tool is not None:
        parts.append(e.tool)
    if e.call is not None:
        parts.append(e.call)
    if e.evidence_ids:
        parts.append("-> " + ", ".join(e.evidence_ids))
    if e.model is not None:
        parts.append(f"model={e.model} {e.latency_ms:.0f}ms tokens={e.prompt_tokens}+{e.completion_tokens}")
    if e.validation is not None and e.validation != "passed":
        parts.append(e.validation)
    if e.detail is not None:
        parts.append(f"[{e.detail}]")
    return " ".join(parts)


def format_source(ev: Evidence) -> list[str]:
    number = ev.value / ev.scale if isinstance(ev.value, float) else None
    lines = [f"  [{ev.evidence_id}] {ev.label} = {ev.display or '(empty)'}{unit_note(ev.unit, ev.scale, number)}"]
    lines.append(f"       table {ev.table_id} {ev.table_title!r} | row {ev.row_label!r} | column {ev.column_label!r}"
                 + (f" | period end {ev.period_end.isoformat()}" if ev.period_end is not None else ""))
    how = f"       kind {ev.kind} | origin {ev.origin}"
    if ev.formula is not None:
        how += f" | formula {ev.formula}"
    if ev.scale != 1:
        how += f" | scale x{ev.scale}"
    lines.append(how)
    lines.append(f"       file sha256 {ev.file_sha256[:12]} | modified {ev.file_modified}"
                 + (f" | as of {ev.file_as_of.isoformat()}" if ev.file_as_of is not None else "")
                 + f" | {ev.version_role}")
    if ev.error is not None:
        lines.append(f"       ERROR value {ev.error}")
    if ev.hidden:
        lines.append(f"       HIDDEN ({ev.hidden_reason})")
    if ev.note is not None:
        lines.append(f"       note ({ev.note_author}): {ev.note}")
    for c in ev.conflicts:
        lines.append(f"       CONFLICT: {c.label} shows {c.display} ({c.version_role})")
    return lines


def format_answer(answer: Answer) -> list[str]:
    head = f"Answer ({answer.status.value}" + (f", {answer.reason}" if answer.reason is not None else "") + "):"
    lines = [head, f"  {answer.explanation}" if answer.explanation else "  (no explanation)"]
    if answer.facts:
        lines.append("Computed facts:")
        for f in answer.facts:
            lines.append(f"  [{f.fact_id}] {f.text}" + (f" | check: {f.check}" if f.check is not None else ""))
            lines.append(f"       inputs: {', '.join(f.inputs)}")
    lines.append("Sources:")
    if answer.sources:
        for ev in answer.sources:
            lines.extend(format_source(ev))
    else:
        lines.append("  none cited")
    if answer.consulted:
        lines.append("Tables consulted:")
        for t in answer.consulted:
            lines.append(f"  {t.table_id} {t.file} / {t.sheet} | {t.title}")
    m = answer.metadata
    lines.append(f"Run {m.run_id} | model {m.model} | index {m.index_id} ({m.files_indexed} files) | "
                 f"model calls {m.model_calls} | tool calls {m.tool_calls} | "
                 f"tokens {m.prompt_tokens}+{m.completion_tokens} | {m.latency_ms:.0f} ms")
    return lines


def _default_model() -> ChatModel:
    model = os.environ.get("MISTRAL_MODEL", "")
    key = os.environ.get("MISTRAL_API_KEY", "")
    if not model or not key:
        raise SystemExit("set MISTRAL_MODEL and MISTRAL_API_KEY to ask questions")
    return MistralClient(ModelConfig(model=model, api_key=SecretStr(key)))


def main(
    argv: list[str] | None = None,
    *,
    model_factory: Callable[[], ChatModel] | None = None,
    data_dir: Path | None = None,
    out: TextIO | None = None,
) -> int:
    args = sys.argv[1:] if argv is None else argv
    stream = out or sys.stdout
    folder = data_dir or default_data_dir()

    def say(text: str) -> None:
        stream.write(text + "\n")

    if not args or args[0] not in ("index", "ask"):
        say(USAGE)
        return 2
    if args[0] == "index":
        rep = report(build_index(folder))
        say(f"Indexed {rep.files} files, {rep.sheets} sheets, {rep.tables} tables, {rep.rows} data rows "
            f"from {rep.data_dir} (index {rep.index_id}).")
        for f in rep.superseded_files:
            say(f"  superseded: {f}")
        for s in rep.skipped:
            say(f"  skipped: {s.file}" + (f" / {s.sheet}" if s.sheet is not None else "") + f": {s.reason}")
        return 0
    rest = args[1:]
    as_json = "--json" in rest
    question = " ".join(a for a in rest if a != "--json").strip()
    if not question:
        say(USAGE)
        return 2
    model = (model_factory or _default_model)()
    tracer = Tracer()
    outcome: RunOutcome = asyncio.run(ask({"question": question}, model, index=build_index(folder), tracer=tracer))
    aclose = getattr(model, "aclose", None)
    if aclose is not None:
        asyncio.run(aclose())
    if as_json:
        say(outcome.answer.model_dump_json(indent=2))
        return 0
    say("Progress:")
    for e in tracer.events:
        say(format_event(e))
    for line in format_answer(outcome.answer):
        say(line)
    return 0
