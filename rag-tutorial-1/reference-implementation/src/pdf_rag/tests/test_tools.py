import pytest
from langchain_core.documents import Document
from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_core.vectorstores import InMemoryVectorStore
from pydantic import ValidationError

from pdf_rag.tools import make_search_tool


def _store(*docs: Document) -> InMemoryVectorStore:
    store = InMemoryVectorStore(DeterministicFakeEmbedding(size=64))
    store.add_documents(list(docs))
    return store


def _call(query: str) -> dict[str, object]:
    return {"type": "tool_call", "id": "c1", "name": "search_pdfs", "args": {"query": query}}


def test_search_tool_tags_passages_with_file_and_page() -> None:
    doc = Document(
        id="policy.pdf:p2:c0",
        page_content="Refunds are issued within 5 business days.",
        metadata={"source_file": "policy.pdf", "page": 2},
    )
    search = make_search_tool(_store(doc), k=1)

    msg = search.invoke(_call("refunds"))

    assert msg.content.startswith("[policy.pdf p.2]\nRefunds are issued")
    assert "vector_score" not in msg.content  # scores and IDs are for people, not the model
    assert "policy.pdf:p2:c0" not in msg.content
    assert msg.artifact[0].id == "policy.pdf:p2:c0"
    assert isinstance(msg.artifact[0].metadata["vector_score"], float)


def test_search_tool_reports_empty_index() -> None:
    search = make_search_tool(_store())

    msg = search.invoke(_call("anything"))

    assert msg.content == "No matching passages found."
    assert msg.artifact == []


@pytest.mark.parametrize("query", ["", "   ", "x" * 201])
def test_search_tool_rejects_empty_or_huge_queries(query: str) -> None:
    with pytest.raises(ValidationError):
        make_search_tool(_store()).invoke(_call(query))


def test_search_tool_schema_describes_its_argument() -> None:
    query = make_search_tool(_store()).args["query"]

    assert query["maxLength"] == 200
    assert "keywords" in query["description"]
