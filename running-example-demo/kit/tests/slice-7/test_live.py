"""Slice 7: end to end with the real Mistral model. Costs tokens. Deselected unless you pass -m live."""

import os

import pytest

from harness.harness import run_question
from harness.model_client import MistralClient, ModelConfig
from harness.schemas import Answer, Status

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(
        os.getenv("MISTRAL_API_KEY", "") == "" or os.getenv("MISTRAL_MODEL", "") == "",
        reason="set MISTRAL_API_KEY and MISTRAL_MODEL to run live tests",
    ),
]


async def _ask(question: str) -> Answer:
    client = MistralClient(ModelConfig.from_env())
    try:
        outcome = await run_question({"question": question, "user_id": "sean"}, client)
    finally:
        await client.aclose()
    return outcome.answer


async def test_live_ka1_exact_total() -> None:
    a = await _ask("What was total exposure to Acme Corp as of 2026-12-31?")
    assert a.status == Status.ANSWERED
    assert a.value == 1_750_000.0
    assert set(a.citations) == {"EXP-002", "EXP-003"}
    assert {(s.file, s.line, s.quote) for s in a.sources} == {
        ("exposures.csv", 3, "EXP-002,CP-001,2026-12-31,1500000,USD"),
        ("exposures.csv", 4, "EXP-003,CP-001,2026-12-31,250,USD_THOUSANDS"),
    }


async def test_live_ka3_missing_date_is_not_zero() -> None:
    a = await _ask("What was exposure to Acme Corp as of 2026-06-30?")
    assert a.status == Status.UNANSWERED
    assert a.value is None and a.sources == []
