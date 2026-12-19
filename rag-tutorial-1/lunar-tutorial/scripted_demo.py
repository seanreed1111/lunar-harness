"""Run three turns of a scripted conversation through the real agent and CLI code.

No API keys and no network: a fake chat model plays back fixed replies, and a
small in-memory store holds two passages. Run it from the repository root:

    uv run python "$RT/lunar-tutorial/scripted_demo.py"
"""

from collections.abc import Sequence
from typing import Any, override

from langchain_core.documents import Document
from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, ToolCall
from langchain_core.vectorstores import InMemoryVectorStore

from pdf_rag.agent import build_agent
from pdf_rag.cli import ask


class ScriptedModel(GenericFakeChatModel):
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


def main() -> None:
    store = InMemoryVectorStore(DeterministicFakeEmbedding(size=64))
    store.add_documents(
        [
            Document(
                id="policy.pdf:p1:c0",
                page_content="Approved refunds are issued to the original payment method "
                "within 5 business days of approval.",
                metadata={"source_file": "policy.pdf", "page": 1},
            ),
            Document(
                id="msa-acme-2025.pdf:p3:c0",
                page_content="9.1 Either party may terminate this agreement for convenience "
                "with 60 days' written notice.",
                metadata={"source_file": "msa-acme-2025.pdf", "page": 3},
            ),
        ]
    )
    replies = [
        # Turn 1: two searches at once, a page range (rejected), then a fixed answer.
        AIMessage("", tool_calls=[search("refund time", "s1"), search("termination notice", "s2")]),
        final(
            "Refunds take 5 business days [policy.pdf p.1-2].",
            ("policy.pdf", 1, "within 5 business days"),
            call_id="a1",
        ),
        final(
            "Refunds take 5 business days [policy.pdf p.1]. Acme can end the contract "
            "with 60 days' written notice [msa-acme-2025.pdf p.3].",
            ("policy.pdf", 1, "within 5 business days"),
            ("msa-acme-2025.pdf", 3, "60 days' written notice"),
            call_id="a2",
        ),
        # Turn 2: no new search. One quote is wrong, and one page was never retrieved.
        final(
            "Members get refunds in 2 days [policy.pdf p.2], and notice is 90 days "
            "[msa-acme-2025.pdf p.3].",
            ("policy.pdf", 2, "within 2 business days"),
            ("msa-acme-2025.pdf", 3, "90 days' written notice"),
            call_id="a3",
        ),
    ]
    agent = build_agent(store, model=ScriptedModel(messages=iter(replies)))
    print("=== Turn 1: How long do refunds take, and how do we end the Acme contract?")
    ask(agent, "How long do refunds take, and how do we end the Acme contract?", "demo")
    print("\n=== Turn 2: What about members, and is the notice period 90 days?")
    ask(agent, "What about members, and is the notice period 90 days?", "demo")


if __name__ == "__main__":
    main()
