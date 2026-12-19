"""Step 0: the simplest thing that works. It runs, and it is wrong. Kept as a baseline."""

from __future__ import annotations

from harness.data import get_dataset
from harness.model_client import ChatModel


async def naive_answer(question: str, model: ChatModel) -> str:
    # Dump every row into the prompt and hope. No validation, no tools, no limits.
    ds = get_dataset()
    prompt = (
        f"Data: {ds.model_dump_json(include={'exposures', 'counterparties'})}\n"
        f'Question: {question}\nReply as JSON: {{"answer": "..."}}'
    )
    result = await model.complete_json([{"role": "user", "content": prompt}])
    return str(result.data["answer"])
