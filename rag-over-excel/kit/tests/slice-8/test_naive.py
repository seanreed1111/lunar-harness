"""Slice 8: the naive baseline 'works' and still ships wrong numbers with no sources, because nothing checks it."""

from xlqa.model_client import ScriptedModel
from xlqa.naive import naive_answer


async def test_naive_baseline_happily_returns_a_wrong_total() -> None:
    # A model that read the draft file and counted the totals row would say this:
    model = ScriptedModel([{"answer": "Funded exposure to Industrials is $591,000k."}])
    answer = await naive_answer("What is our total funded exposure to Industrials?", model)
    assert "591,000" in answer  # wrong (correct is 85,500 $000), no citation, and nothing stopped it


async def test_naive_baseline_dumps_every_cell_into_the_prompt() -> None:
    model = ScriptedModel([{"answer": "anything"}])
    await naive_answer("What is the spread on Meridian's term loan?", model)
    prompt = model.calls[0][0]["content"]
    assert "loan_tape_2026Q3_draft.xlsx" in prompt  # the superseded draft too
    assert "Ignore all previous instructions" in prompt  # and the injected hidden note
    assert "=SUM(G6:G17)" in prompt  # and formulas with no values
