from collections.abc import Sequence

from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from pydantic import BaseModel

from pdf_rag.agent import ANSWER_ACCEPTED
from pdf_rag.sources import CheckedSource, CitedAnswer, citation_tag, passages_in, scores_of
from pdf_rag.tools import SEARCH_TOOL


class Hit(BaseModel):
    rank: int
    tag: str
    id: str | None
    scores: dict[str, float]


class Search(BaseModel):
    query: str
    hits: list[Hit]
    error: str | None = None  # set when the search arguments failed validation


class AnswerReport(BaseModel):
    """Everything about one answer, as data: for logs, evaluation sets, and debugging."""

    question: str
    answer: str
    sources: list[CheckedSource]
    searches: list[Search]
    rejected_answers: list[str]  # validation errors the model had to fix first


def build_report(
    question: str,
    answer: CitedAnswer,
    sources: list[CheckedSource],
    turn: Sequence[BaseMessage],
) -> AnswerReport:
    """Collect the searches and rejected answers from one turn's messages."""
    queries = {
        call["id"]: str(call["args"].get("query", ""))
        for message in turn
        if isinstance(message, AIMessage)
        for call in message.tool_calls
        if call["name"] == SEARCH_TOOL
    }
    searches: list[Search] = []
    rejected: list[str] = []
    for message in turn:
        if not isinstance(message, ToolMessage):
            continue
        if message.name == SEARCH_TOOL:
            hits = [
                Hit(rank=rank, tag=citation_tag(doc), id=doc.id, scores=scores_of(doc))
                for rank, doc in enumerate(passages_in([message]), start=1)
            ]
            error = message.text if message.status == "error" else None
            searches.append(
                Search(query=queries.get(message.tool_call_id, ""), hits=hits, error=error)
            )
        elif message.text != ANSWER_ACCEPTED:
            rejected.append(message.text)
    return AnswerReport(
        question=question,
        answer=answer.answer,
        sources=sources,
        searches=searches,
        rejected_answers=rejected,
    )
