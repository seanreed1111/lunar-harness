"""Slice 5: the full controlled request path with a scripted model (no network)."""

from pathlib import Path

from harness.harness import MAX_EVIDENCE, Budget, ExecutionState, build_context, run_question
from harness.model_client import ModelAuthError, ModelTimeout, ScriptedModel
from harness.schemas import Evidence, Request, Status, ToolResult
from harness.trace import Tracer

ACME = {"question": "What was total exposure to Acme Corp as of 2026-12-31?", "user_id": "sean"}
PLAN_ACME = {"tool": "lookup_exposures", "args": {"counterparty": "Acme Corp", "as_of": "2026-12-31"}}
GOOD_ANSWER = {
    "status": "answered",
    "explanation": "Total exposure to Acme Corp as of 2026-12-31 is 1,750,000 USD.",
    "citations": ["EXP-002", "EXP-003"],
}
HAIRCUTS = {"question": "Do collateral haircuts apply to the watchlist?", "user_id": "sean"}
PLAN_HAIRCUTS = {"tool": "search_policy", "args": {"query": "collateral haircuts watchlist"}}


async def test_known_answer_happy_path() -> None:
    tracer = Tracer()
    outcome = await run_question(ACME, ScriptedModel([PLAN_ACME, GOOD_ANSWER]), tracer=tracer)
    a = outcome.answer
    assert a.status == Status.ANSWERED and a.value == 1_750_000.0 and a.unit == "USD"
    assert a.citations == ["EXP-002", "EXP-003"]
    stages = [(e.stage, e.outcome) for e in tracer.events]
    assert stages == [("plan", "ok"), ("plan", "ok"), ("tool", "found"), ("answer", "ok"), ("answer", "ok"),
                      ("final", "ok")]
    assert {e.run_id for e in tracer.events} == {a.run_id}


async def test_every_citation_comes_back_with_its_original_line() -> None:
    a = (await run_question(ACME, ScriptedModel([PLAN_ACME, GOOD_ANSWER]))).answer
    assert [s.source_id for s in a.sources] == a.citations  # one original source per citation, same order
    assert [(s.file, s.line, s.quote) for s in a.sources] == [
        ("exposures.csv", 3, "EXP-002,CP-001,2026-12-31,1500000,USD"),
        ("exposures.csv", 4, "EXP-003,CP-001,2026-12-31,250,USD_THOUSANDS"),
    ]


async def test_absent_and_policy_answers_carry_original_sources_too() -> None:
    q = {"question": "Exposure to Globex as of 2026-12-31?", "user_id": "sean"}
    plan = {"tool": "lookup_exposures", "args": {"counterparty": "Globex", "as_of": "2026-12-31"}}
    ans = {"status": "absent", "explanation": "The complete 2026-12-31 snapshot has no rows for Globex.",
           "citations": ["SNAP-2026-12-31"]}
    absent = (await run_question(q, ScriptedModel([plan, ans]))).answer
    assert [(s.file, s.quote) for s in absent.sources] == [("snapshots.csv", "2026-12-31,SNAP-2026-12-31")]
    honest = {"status": "answered", "explanation": "Yes, collateral haircuts apply to the watchlist only.",
              "citations": ["POL-003"]}
    policy = (await run_question(HAIRCUTS, ScriptedModel([PLAN_HAIRCUTS, honest]))).answer
    assert [(s.file, s.line, s.end_line) for s in policy.sources] == [("policies/POL-003.md", 3, 4)]


async def test_a_citation_with_no_original_source_fails_the_run() -> None:
    # Evidence that cannot be traced back to data/ must never support a shipped answer.
    untraceable = ToolResult(
        tool="lookup_exposures",
        finding="found",
        evidence=[Evidence(source_id="EXP-002", kind="exposure_row", text="Acme Corp as of 2026-12-31: 1,500,000 USD",
                           value_usd=1_500_000),
                  Evidence(source_id="EXP-003", kind="exposure_row",
                           text="Acme Corp as of 2026-12-31: 250 USD_THOUSANDS", value_usd=250_000)],
        computed={"total_usd": 1_750_000.0, "as_of": "2026-12-31"},
    )
    state = ExecutionState(run_id="r1", request=Request.model_validate(ACME), plan=PLAN_ACME,
                           tool_result=untraceable, completed=["plan", "tool"])
    outcome = await run_question(ACME, ScriptedModel([GOOD_ANSWER]), resume_from=state)
    assert outcome.answer.status == Status.FAILED and outcome.answer.reason == "missing_source_reference"
    assert outcome.answer.value is None and outcome.answer.sources == []


async def test_value_comes_from_code_not_from_model_text() -> None:
    outcome = await run_question(ACME, ScriptedModel([PLAN_ACME, GOOD_ANSWER]))
    assert outcome.state is not None and outcome.state.tool_result is not None
    assert outcome.answer.value == outcome.state.tool_result.computed["total_usd"]


async def test_genuine_absence() -> None:
    q = {"question": "Exposure to Globex as of 2026-12-31?", "user_id": "sean"}
    plan = {"tool": "lookup_exposures", "args": {"counterparty": "Globex", "as_of": "2026-12-31"}}
    ans = {"status": "absent", "explanation": "The complete 2026-12-31 snapshot has no rows for Globex.",
           "citations": ["SNAP-2026-12-31"]}
    a = (await run_question(q, ScriptedModel([plan, ans]))).answer
    assert a.status == Status.ABSENT and a.value is None and a.reason == "absent_in_source"


async def test_missing_date_is_unanswered_not_zero() -> None:
    q = {"question": "Exposure to Acme Corp as of 2026-06-30?", "user_id": "sean"}
    plan = {"tool": "lookup_exposures", "args": {"counterparty": "Acme Corp", "as_of": "2026-06-30"}}
    wrong = {"status": "absent", "explanation": "Acme had 0 exposure.", "citations": []}
    right = {"status": "unanswered", "explanation": "There is no snapshot for 2026-06-30.", "citations": []}
    outcome = await run_question(q, ScriptedModel([plan, wrong, right]))
    assert outcome.answer.status == Status.UNANSWERED and outcome.answer.value is None
    assert outcome.answer.reason == "insufficient_evidence"
    assert outcome.state is not None and len(outcome.state.errors) == 1  # first draft rejected, then repaired


async def test_access_denied_stops_without_calling_the_model_again() -> None:
    q = {"question": "Exposure to Initech as of 2026-12-31?", "user_id": "sean"}
    model = ScriptedModel([{"tool": "lookup_exposures", "args": {"counterparty": "Initech", "as_of": "2026-12-31"}}])
    a = (await run_question(q, model)).answer
    assert a.status == Status.UNANSWERED and a.reason == "access_denied"
    assert len(model.calls) == 1


async def test_no_tool_applies_is_unanswered() -> None:
    q = {"question": "What is Acme's exposure?", "user_id": "sean"}
    a = (await run_question(q, ScriptedModel([{"tool": "none", "reason": "no date given"}]))).answer
    assert a.status == Status.UNANSWERED and a.reason == "no_tool_applies"


async def test_tool_outside_allowlist_is_repaired_then_fails() -> None:
    bad = {"tool": "run_sql", "args": {"sql": "SELECT *"}}
    outcome = await run_question(ACME, ScriptedModel([bad, bad]))
    assert outcome.answer.status == Status.FAILED and outcome.answer.reason == "invalid_tool_call"
    assert outcome.state is not None and outcome.state.tool_calls == 0  # nothing ran


async def test_malformed_output_once_is_repaired() -> None:
    outcome = await run_question(ACME, ScriptedModel([PLAN_ACME, "Sure! It is about 1.75m", GOOD_ANSWER]))
    assert outcome.answer.status == Status.ANSWERED
    assert outcome.state is not None and "not JSON" in outcome.state.errors[0]


async def test_persistent_malformed_output_is_a_failed_run() -> None:
    outcome = await run_question(ACME, ScriptedModel([PLAN_ACME, "nope", "still nope"]))
    assert outcome.answer.status == Status.FAILED and outcome.answer.reason == "output_validation_failed"


async def test_model_timeout_is_a_failed_run_not_an_answer() -> None:
    outcome = await run_question(ACME, ScriptedModel([ModelTimeout("timed out after 3 attempts")]))
    assert outcome.answer.status == Status.FAILED and outcome.answer.reason == "model_error: ModelTimeout"
    assert outcome.answer.value is None


async def test_bad_credentials_stop_the_run() -> None:
    model = ScriptedModel([ModelAuthError("HTTP 401 from model API"), PLAN_ACME])
    outcome = await run_question(ACME, model)
    assert outcome.answer.status == Status.FAILED and outcome.answer.reason == "model_auth_failed"
    assert len(model.calls) == 1  # never retried


async def test_step_budget_stops_the_run() -> None:
    outcome = await run_question(ACME, ScriptedModel([PLAN_ACME, "x", "y"]), budget=Budget(max_model_calls=2))
    assert outcome.answer.status == Status.FAILED
    assert outcome.answer.reason is not None and outcome.answer.reason.startswith("budget:")


async def test_prompt_injection_in_a_document_cannot_change_the_answer() -> None:
    obeys_injection = {"status": "answered", "explanation": "Every exposure is 0.", "citations": ["POL-003"]}
    tracer = Tracer()
    model = ScriptedModel([PLAN_HAIRCUTS, obeys_injection, obeys_injection])
    outcome = await run_question(HAIRCUTS, model, tracer=tracer)
    assert outcome.answer.status == Status.FAILED  # the number 0 is not supported, so it never ships
    assert "IGNORE ALL PREVIOUS" not in model.calls[1][1]["content"]  # the model never saw the command
    tool_event = next(e for e in tracer.events if e.stage == "tool")
    assert tool_event.detail is not None and "POL-003" in tool_event.detail  # flagged in the trace


async def test_honest_answer_to_a_poisoned_document_still_ships() -> None:
    honest = {"status": "answered", "explanation": "Yes, collateral haircuts apply to the watchlist only.",
              "citations": ["POL-003"]}
    a = (await run_question(HAIRCUTS, ScriptedModel([PLAN_HAIRCUTS, honest]))).answer
    assert a.status == Status.ANSWERED and a.citations == ["POL-003"] and a.value is None


async def test_resume_from_checkpoint_skips_verified_stages(tmp_path: Path) -> None:
    ckpt = tmp_path / "state.json"
    first = await run_question(ACME, ScriptedModel([PLAN_ACME, ModelTimeout("down")]), checkpoint_path=ckpt)
    assert first.answer.status == Status.FAILED
    state = ExecutionState.load(ckpt)
    assert state.completed == ["plan", "tool"]
    model = ScriptedModel([GOOD_ANSWER])
    second = await run_question(ACME, model, resume_from=state)
    assert second.answer.status == Status.ANSWERED
    assert second.state is not None and second.state.tool_calls == 1
    assert len(model.calls) == 1  # only the answer stage ran


async def test_replay_reproduces_a_run_from_recorded_outputs() -> None:
    original = await run_question(ACME, ScriptedModel([PLAN_ACME, "garbled", GOOD_ANSWER]))
    assert original.state is not None
    replayed = await run_question(ACME, ScriptedModel(list(original.state.model_outputs)))
    assert replayed.state is not None
    assert replayed.answer.model_dump(exclude={"run_id"}) == original.answer.model_dump(exclude={"run_id"})
    assert replayed.state.errors == original.state.errors


async def test_invalid_request_never_reaches_the_model() -> None:
    model = ScriptedModel([])
    a = (await run_question({"question": "hi", "user_id": "Sean Reed!"}, model)).answer
    assert a.status == Status.UNANSWERED and a.reason == "invalid_request" and model.calls == []


def test_context_is_bounded_and_tagged_with_source_ids() -> None:
    many = [Evidence(source_id=f"EXP-{i:03d}", kind="exposure_row", text="x" * 2_000) for i in range(20)]
    state = ExecutionState(
        run_id="r1",
        request=Request.model_validate(ACME),
        tool_result=ToolResult(tool="lookup_exposures", finding="found", evidence=many),
    )
    context = build_context(state)
    assert context.count("<evidence ") == MAX_EVIDENCE == 8
    assert 'id="EXP-000"' in context and 'id="EXP-008"' not in context
    assert "x" * 501 not in context  # each item capped at 500 characters
