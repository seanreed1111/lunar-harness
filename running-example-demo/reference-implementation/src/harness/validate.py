"""Output checks that do not trust the model: status, citations, and every number in the text."""

from __future__ import annotations

import re

from harness.schemas import DraftAnswer, ToolResult
from harness.trace import strip_instructions

_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
EXPECTED_STATUS = {"found": "answered", "absent": "absent", "no_data": "unanswered"}


def numbers_in(text: str) -> set[float]:
    return {float(m.replace(",", "")) for m in _NUMBER.findall(text)}


def allowed_numbers(result: ToolResult, question: str) -> set[float]:
    allowed = numbers_in(question)
    for ev in result.evidence:
        allowed |= numbers_in(strip_instructions(ev.text))
        if ev.value_usd is not None:
            allowed.add(ev.value_usd)
    for value in result.computed.values():
        allowed |= {float(value)} if isinstance(value, float) else numbers_in(str(value))
    return allowed


def validate_draft(draft: DraftAnswer, result: ToolResult, question: str) -> list[str]:
    errors: list[str] = []
    expected = EXPECTED_STATUS[result.finding]
    if draft.status != expected:
        errors.append(f"status must be '{expected}' for this evidence, got '{draft.status}'")
    evidence_ids = {ev.source_id for ev in result.evidence}
    unknown = sorted(set(draft.citations) - evidence_ids)
    if unknown:
        errors.append(f"cites sources that were not provided: {unknown}")
    if draft.status in ("answered", "absent") and not draft.citations:
        errors.append("an answered or absent status needs at least one citation")
    if result.tool == "lookup_exposures" and result.finding == "found":
        missing = sorted(evidence_ids - set(draft.citations))
        if missing:
            errors.append(f"every row in the total must be cited; missing {missing}")
    unsupported = sorted(numbers_in(draft.explanation) - allowed_numbers(result, question))
    if unsupported:
        errors.append(f"numbers not supported by evidence: {unsupported}")
    return errors
