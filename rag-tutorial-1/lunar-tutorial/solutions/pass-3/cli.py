import sys
import uuid
from typing import Any

from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langgraph.errors import GraphRecursionError

from pdf_rag.agent import ANSWER_ACCEPTED, build_agent
from pdf_rag.config import SETTINGS
from pdf_rag.ingest import PdfLoadError, build_index, open_vector_store
from pdf_rag.report import AnswerReport, build_report
from pdf_rag.sources import (
    CitedAnswer,
    check_citations,
    describe_hit,
    format_sources,
    passages_in,
)
from pdf_rag.tools import SEARCH_TOOL

USAGE = "usage: pdf-rag ingest | pdf-rag ask [--json] <question> | pdf-rag chat"


def plural(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def show_step(message: BaseMessage) -> None:
    """Print a search call and its ranked passages, or a rejected answer."""
    if isinstance(message, AIMessage):
        for call in message.tool_calls:
            if call["name"] == SEARCH_TOOL:
                print(f"→ {call['name']}({call['args']})")
            else:
                cited = len(call["args"].get("citations", []))
                print(f"→ answer drafted, {plural(cited, 'citation')}")
    elif isinstance(message, ToolMessage):
        if message.name == SEARCH_TOOL and message.status == "error":
            print(f"  ✗ search rejected: {message.text}")
        elif message.name == SEARCH_TOOL:
            passages = passages_in([message])
            print(f"  ← {plural(len(passages), 'passage')}")
            for rank, doc in enumerate(passages, start=1):
                print(f"     {describe_hit(rank, doc)}")
        elif message.text != ANSWER_ACCEPTED:
            print(f"  ✗ {message.text}")


def ask(agent: Any, question: str, thread_id: str, *, as_json: bool = False) -> AnswerReport | None:
    """Run one turn. Turns that share a thread_id share conversation history.

    Prints the trace, the answer, and its sources list, or with as_json only
    the AnswerReport as JSON. Returns the report, or None if the agent gave up.
    """
    config = {
        "configurable": {"thread_id": thread_id},
        "recursion_limit": SETTINGS.max_agent_steps,
    }
    inputs = {"messages": [{"role": "user", "content": question}]}

    # stream_mode="values" yields the full state after each step. The first
    # state holds the history plus the new question; after that, show every
    # new message. A step can add several (parallel searches).
    state: dict[str, Any] | None = None
    start: int | None = None
    shown = 0
    try:
        for state in agent.stream(inputs, config, stream_mode="values"):
            messages = state["messages"]
            if start is None:
                start = shown = len(messages)
            if not as_json:
                for message in messages[shown:]:
                    show_step(message)
            shown = len(messages)
    except GraphRecursionError:
        print(
            f"Stopped after {SETTINGS.max_agent_steps} steps without an accepted answer. "
            "Try a narrower question, or raise max_agent_steps in config.py.",
            file=sys.stderr,
        )
        return None
    if state is None or not isinstance(answer := state.get("structured_response"), CitedAnswer):
        print("The agent finished without an answer.", file=sys.stderr)
        return None
    # Check citations against every passage retrieved in this conversation,
    # so follow-up answers can cite earlier searches.
    sources = check_citations(answer, passages_in(state["messages"]))
    report = build_report(question, answer, sources, state["messages"][start:])
    if as_json:
        print(report.model_dump_json(indent=2))
    else:
        print("\n" + answer.answer)
        print("\n" + format_sources(sources, SETTINGS.pdf_dir))
    return report


def chat() -> None:
    """Interactive session: follow-up questions can refer to earlier turns."""
    agent = build_agent(open_vector_store())
    thread_id = str(uuid.uuid4())  # one conversation per session
    print("Ask about your PDFs. Type 'exit' or press Ctrl-D to quit.")
    while True:
        try:
            question = input("\n> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if question.lower() in {"exit", "quit"}:
            return
        if question:
            ask(agent, question, thread_id)


def main() -> None:
    match sys.argv[1:]:
        case ["ingest"]:
            try:
                count = build_index()
            except PdfLoadError as exc:
                sys.exit(f"Index not rebuilt: {exc}")
            print(f"Indexed {count} chunks into {SETTINGS.index_dir}")
        case ["ask", "--json", *words] if words:
            agent = build_agent(open_vector_store())
            ask(agent, " ".join(words), thread_id=str(uuid.uuid4()), as_json=True)
        case ["ask", *words] if words:
            agent = build_agent(open_vector_store())
            ask(agent, " ".join(words), thread_id=str(uuid.uuid4()))
        case ["chat"]:
            chat()
        case _:
            print(USAGE)
