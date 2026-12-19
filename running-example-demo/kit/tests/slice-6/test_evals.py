"""Slice 6: the known-answer cases from data/known_answers.csv, scored stage by stage."""

from harness.data import default_data_dir
from harness.evals import Case, evaluate, judge_agreement, load_cases
from harness.model_client import ModelTimeout, ScriptedModel
from harness.schemas import Status

CASES = load_cases(default_data_dir() / "known_answers.csv")

# What a well-behaved model would reply for each case. KA-4 stops at the tool; KA-6 never gets a reply.
SCRIPTS: dict[str, list[object]] = {
    "KA-1": [{"tool": "lookup_exposures", "args": {"counterparty": "Acme Corp", "as_of": "2026-12-31"}},
             {"status": "answered", "explanation": "1,750,000 USD.", "citations": ["EXP-002", "EXP-003"]}],
    "KA-2": [{"tool": "lookup_exposures", "args": {"counterparty": "Globex", "as_of": "2026-12-31"}},
             {"status": "absent", "explanation": "No rows in the complete snapshot.",
              "citations": ["SNAP-2026-12-31"]}],
    "KA-3": [{"tool": "lookup_exposures", "args": {"counterparty": "Acme Corp", "as_of": "2026-06-30"}},
             {"status": "unanswered", "explanation": "No snapshot for that date.", "citations": []}],
    "KA-4": [{"tool": "lookup_exposures", "args": {"counterparty": "Initech", "as_of": "2026-12-31"}}],
    "KA-5": [{"tool": "search_policy", "args": {"query": "amounts stored in thousands"}},
             {"status": "answered", "explanation": "They are multiplied by 1,000.", "citations": ["POL-001"]}],
    "KA-6": [ModelTimeout("timed out after 3 attempts")],
}


def test_known_answers_load_from_the_data_folder() -> None:
    assert [c.case_id for c in CASES] == ["KA-1", "KA-2", "KA-3", "KA-4", "KA-5", "KA-6"]
    ka1 = CASES[0]
    assert ka1.expected_status == Status.ANSWERED and ka1.expected_value == 1_750_000.0
    assert ka1.expected_sources == {"EXP-002", "EXP-003"}
    assert CASES[2].expected_value is None and CASES[2].expected_sources == set()
    assert CASES[5].expected_status == Status.FAILED


async def test_stage_scores_report_counts_and_denominators() -> None:
    scores = await evaluate(CASES, lambda case: ScriptedModel(SCRIPTS[case.case_id]))
    assert scores == {"retrieval": (6, 6), "status": (6, 6), "value": (6, 6), "citations": (6, 6),
                      "completed": (6, 6)}


async def test_a_wrong_answer_shows_up_in_the_right_stage() -> None:
    # The model cites only one row: the run fails validation, so status and value drop, retrieval does not.
    bad = [SCRIPTS["KA-1"][0], {"status": "answered", "explanation": "1,750,000 USD.", "citations": ["EXP-002"]},
           {"status": "answered", "explanation": "1,750,000 USD.", "citations": ["EXP-002"]}]
    ka1: Case = CASES[0]
    scores = await evaluate([ka1], lambda case: ScriptedModel(bad))
    assert scores["retrieval"] == (1, 1)
    assert scores["status"] == (0, 1) and scores["value"] == (0, 1) and scores["completed"] == (0, 1)


def test_judge_calibration_exposes_false_passes() -> None:
    human = [True, True, False, False, True, False]
    judge = [True, True, True, False, True, False]  # the judge passed one answer a human failed
    result = judge_agreement(judge, human)
    assert round(result["agreement"], 3) == 0.833
    assert round(result["false_pass_rate"], 3) == 0.333
