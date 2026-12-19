"""Check the model's draft against the evidence before anything reaches the user."""

import re

from xlqa.schemas import DraftAnswer, Evidence, Fact, ToolResult
from xlqa.trace import strip_instructions
from xlqa.values import format_number

NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
CITATION_ID = re.compile(r"\b[EF]\d+\b")


def numbers_in(text: str) -> set[float]:
    return {float(m.replace(",", "")) for m in NUMBER.findall(text)}


def _value_numbers(value: float | str | bool | None) -> set[float]:
    if isinstance(value, bool) or value is None:
        return set()
    if isinstance(value, float | int):
        return {abs(float(value)), abs(round(float(value), 2))}
    return numbers_in(value)


def allowed_numbers(evidence: list[Evidence], facts: list[Fact], question: str) -> set[float]:
    """Numbers the explanation may contain: from the question, evidence (injected text removed) and facts."""
    allowed = numbers_in(question)
    for ev in evidence:
        allowed |= numbers_in(strip_instructions(ev.text))
        allowed |= _value_numbers(ev.value)
        for conflict in ev.conflicts:
            allowed |= numbers_in(conflict.display)
    for fact in facts:
        allowed |= numbers_in(fact.text)
        allowed |= _value_numbers(fact.value)
        allowed |= _value_numbers(fact.stored_value)
        if fact.value is not None:
            allowed |= numbers_in(format_number(fact.value))
    return allowed


def validate_draft(draft: DraftAnswer, results: list[ToolResult], question: str) -> list[str]:
    errors: list[str] = []
    evidence = {e.evidence_id: e for r in results for e in r.evidence}
    facts = {f.fact_id: f for r in results for f in r.facts}
    known = set(evidence) | set(facts)
    findings = {r.finding for r in results}

    unknown = sorted(set(draft.citations) - known)
    if unknown:
        errors.append(f"cites ids that were not provided: {unknown}")
    if draft.status in ("answered", "no_match") and not draft.citations:
        errors.append("an answered or no_match status needs at least one citation")
    if draft.status == "not_covered" and draft.citations:
        errors.append("a not_covered answer must not cite anything")
    if draft.status == "answered" and results and findings == {"no_match"}:
        errors.append("status must be 'no_match': every search matched no rows")
    if draft.status == "no_match" and "no_match" not in findings:
        errors.append("status 'no_match' needs a search that matched no rows")
    if draft.status == "answered" and not results:
        errors.append("status 'answered' needs evidence; no tool was run")

    text = CITATION_ID.sub(" ", draft.explanation)
    unsupported = sorted(numbers_in(text) - allowed_numbers(list(evidence.values()), list(facts.values()), question))
    if unsupported:
        errors.append(f"numbers not supported by evidence: {unsupported}")
    return errors
