import json
from collections.abc import Sequence
from typing import Any, override

import pytest
from langchain_core.documents import Document
from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, ToolCall
from langchain_core.vectorstores import InMemoryVectorStore

from pdf_rag.agent import build_agent, explain_rejection
from pdf_rag.cli import ask
from pdf_rag.sources import CitedAnswer


class ScriptedModel(GenericFakeChatModel):
    """Plays back fixed replies, so the whole agent loop runs offline."""

    @override
    def bind_tools(self, tools: Sequence[Any], **kwargs: Any) -> "ScriptedModel":
        return self


def search(query: str, call_id: str) -> ToolCall:
    return {"name": "search_pdfs", "args": {"query": query}, "id": call_id}


def final(answer: str, *citations: tuple[str, int, str], call_id: str) -> AIMessage:
    args = {
        "answer": answer,
        "citations": [{"source_file": f, "page": p, "quote": q} for f, p, q in citations],
    }
    return AIMessage("", tool_calls=[{"name": "CitedAnswer", "args": args, "id": call_id}])


@pytest.fixture
def agent() -> Any:
    store = InMemoryVectorStore(DeterministicFakeEmbedding(size=64))
    store.add_documents(
        [
            Document(
                id="policy.pdf:p2:c0",
                page_content="Refunds are issued within 5 business days.",
                metadata={"source_file": "policy.pdf", "page": 2},
            )
        ]
    )
    replies = [
        # Turn 1: two searches in one step, then an answer with a page range,
        # which fails validation, then the corrected answer.
        AIMessage("", tool_calls=[search("refunds", "s1"), search("refund time", "s2")]),
        final("5 days [policy.pdf p.2-3].", ("policy.pdf", 2, "5 business days"), call_id="a1"),
        final("5 days [policy.pdf p.2].", ("policy.pdf", 2, "5 business days"), call_id="a2"),
        # Turn 2: a follow-up with no new search. It cites the page found in
        # turn 1, and a page that was never retrieved.
        final(
            "Yes: 5 days [policy.pdf p.2], or 2 for members [policy.pdf p.9].",
            ("policy.pdf", 2, "within 5 business days"),
            ("policy.pdf", 9, "2 business days"),
            call_id="a3",
        ),
        # Turn 3: an empty search is rejected, the retry runs, and the answer
        # says the documents don't cover the question.
        AIMessage("", tool_calls=[search("  ", "s3")]),
        AIMessage("", tool_calls=[search("late fees", "s4")]),
        final("The documents do not cover late fees.", call_id="a4"),
    ]
    return build_agent(store, model=ScriptedModel(messages=iter(replies)))


def test_trace_answer_and_checked_sources(agent: Any, capsys: pytest.CaptureFixture[str]) -> None:
    ask(agent, "How long do refunds take?", thread_id="t1")
    first = capsys.readouterr().out
    report = ask(agent, "Are you sure?", thread_id="t1")
    second = capsys.readouterr().out

    # Both parallel searches are shown, with the passage's tag, score and ID.
    assert first.count("1. [policy.pdf p.2]  vector_score=") == 2
    assert "id=policy.pdf:p2:c0" in first
    assert "✗ Answer rejected: Write each citation as [file.pdf p.N]" in first
    assert "\n5 days [policy.pdf p.2].\n" in first
    assert "policy.pdf#page=2" in first
    assert '✓ quote found: "5 business days"' in first
    # The follow-up verifies against turn 1's search and flags the unseen page.
    assert "→ search_pdfs" not in second
    assert "  [policy.pdf p.2]  file://" in second
    assert "! [policy.pdf p.9] matches no passage retrieved" in second
    assert report is not None
    assert [s.status for s in report.sources] == ["verified", "not_retrieved"]
    assert report.searches == []  # this turn ran no search


def test_json_report_holds_searches_errors_and_sources(
    agent: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    ask(agent, "How long do refunds take?", thread_id="t2")
    ask(agent, "Are you sure?", thread_id="t2")
    capsys.readouterr()

    ask(agent, "What are the late fees?", thread_id="t2", as_json=True)
    data = json.loads(capsys.readouterr().out)  # nothing but JSON on stdout

    assert data["answer"] == "The documents do not cover late fees."
    assert data["sources"] == []
    rejected, retried = data["searches"]
    assert rejected["error"] and rejected["hits"] == []
    assert retried["query"] == "late fees"
    assert retried["hits"][0]["id"] == "policy.pdf:p2:c0"
    assert set(retried["hits"][0]["scores"]) == {"vector_score"}


def test_rejection_message_names_the_field_and_the_fix() -> None:
    try:
        CitedAnswer.model_validate(
            {"answer": "x [a.pdf p.1]", "citations": [{"source_file": "a.pdf", "page": 1}]}
        )
    except ValueError as exc:
        message = explain_rejection(exc)
    else:
        raise AssertionError("expected a validation error")

    assert message == (
        "Answer rejected: citations.0.quote: Field required. "
        "Fix it and call CitedAnswer again."
    )
