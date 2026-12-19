"""Slice 2: the step-0 baseline 'works' and still ships a wrong number, because nothing checks it."""

from harness.model_client import ScriptedModel
from harness.naive import naive_answer


async def test_naive_baseline_happily_returns_a_doubled_total() -> None:
    # A model that joined the duplicate mapping row and ignored units would say this:
    model = ScriptedModel([{"answer": "Total exposure to Acme Corp is 3,000,500 USD."}])
    answer = await naive_answer("Total exposure to Acme Corp as of 2026-12-31?", model)
    assert "3,000,500" in answer  # wrong (correct is 1,750,000), and nothing stopped it


async def test_naive_baseline_dumps_every_row_into_the_prompt() -> None:
    model = ScriptedModel([{"answer": "anything"}])
    await naive_answer("Total exposure to Acme Corp as of 2026-12-31?", model)
    prompt = model.calls[0][0]["content"]
    assert "EXP-001" in prompt and "EXP-004" in prompt  # even the rows for other dates and desks
