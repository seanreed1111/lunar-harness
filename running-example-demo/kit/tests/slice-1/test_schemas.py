"""Slice 1: contracts. Bad input is rejected before it costs a model call or reaches a tool."""

from typing import Any

import pytest
from pydantic import TypeAdapter, ValidationError

from harness.schemas import Answer, DraftAnswer, LookupExposuresCall, Request, SourceRef, Status, ToolCall

TOOL_CALL: TypeAdapter[Any] = TypeAdapter(ToolCall)


def test_there_are_exactly_four_statuses() -> None:
    assert [s.value for s in Status] == ["answered", "absent", "unanswered", "failed"]


def test_a_good_request_is_accepted() -> None:
    req = Request(question="Total exposure to Acme Corp as of 2026-12-31?", user_id="sean")
    assert req.user_id == "sean"


@pytest.mark.parametrize(
    "bad",
    [
        {"question": "hi", "user_id": "sean"},  # too short
        {"question": "x" * 501, "user_id": "sean"},  # too long
        {"question": "Total exposure?", "user_id": "Sean Reed!"},  # bad user id
        {"question": "Total exposure?", "user_id": "sean", "admin": True},  # unknown field
    ],
)
def test_bad_requests_are_rejected(bad: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        Request.model_validate(bad)


def test_a_tool_call_is_a_typed_discriminated_union() -> None:
    call = TOOL_CALL.validate_python(
        {"tool": "lookup_exposures", "args": {"counterparty": "Acme Corp", "as_of": "2026-12-31"}}
    )
    assert isinstance(call, LookupExposuresCall)
    assert call.args.as_of.isoformat() == "2026-12-31"
    assert TOOL_CALL.validate_python({"tool": "none", "reason": "no date given"}).tool == "none"


@pytest.mark.parametrize(
    "bad",
    [
        {"tool": "run_sql", "args": {"sql": "SELECT *"}},  # not in the union
        {"tool": "lookup_exposures", "args": {"counterparty": "Acme Corp", "as_of": "last quarter"}},
        {"tool": "lookup_exposures", "args": {"counterparty": "Acme Corp", "as_of": "2026-12-31", "sql": "DROP"}},
        {"tool": "search_policy", "args": {"query": "x"}},  # query too short
    ],
)
def test_bad_tool_calls_are_rejected(bad: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        TOOL_CALL.validate_python(bad)


def test_the_model_cannot_claim_a_failed_status_or_add_fields() -> None:
    with pytest.raises(ValidationError):
        DraftAnswer.model_validate({"status": "failed", "explanation": "x", "citations": []})
    with pytest.raises(ValidationError):
        DraftAnswer.model_validate({"status": "answered", "explanation": "x", "citations": [], "value": 0})


def test_answer_defaults_are_empty_not_zero() -> None:
    a = Answer(run_id="r1", status=Status.FAILED, reason="model_error: ModelTimeout")
    assert a.value is None and a.unit is None and a.citations == [] and a.explanation == ""


def test_source_references_come_from_code_not_from_the_model() -> None:
    ref = {"source_id": "EXP-002", "file": "exposures.csv", "line": 3, "end_line": 3,
           "quote": "EXP-002,CP-001,2026-12-31,1500000,USD"}
    with pytest.raises(ValidationError):  # the model gives ids only; the harness looks up the original
        DraftAnswer.model_validate({"status": "answered", "explanation": "x", "citations": ["EXP-002"],
                                    "sources": [ref]})
    with pytest.raises(ValidationError):  # lines count from 1
        SourceRef.model_validate(ref | {"line": 0})
    assert Answer(run_id="r1", status=Status.UNANSWERED, reason="access_denied").sources == []
