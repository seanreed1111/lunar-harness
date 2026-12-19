from langchain_core.documents import Document
from langchain_core.tools import BaseTool, tool
from langchain_core.vectorstores import VectorStore
from pydantic import BaseModel, ConfigDict, Field

from pdf_rag.sources import citation_tag, with_scores

SEARCH_TOOL = "search_pdfs"


class SearchQuery(BaseModel):
    """Arguments for search_pdfs, validated before the search runs."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    query: str = Field(
        min_length=2,
        max_length=200,
        description="What to look for, phrased as keywords or a short question.",
    )


def format_hit(doc: Document) -> str:
    return f"{citation_tag(doc)}\n{doc.page_content}"


def make_search_tool(vector_store: VectorStore, k: int = 4) -> BaseTool:
    @tool(SEARCH_TOOL, args_schema=SearchQuery, response_format="content_and_artifact")
    def search_pdfs(query: str) -> tuple[str, list[Document]]:
        """Search the indexed PDF library and return the most relevant passages.

        Each passage starts with a [file p.N] tag. Cite it in your answer exactly
        as written, one tag per pair of brackets.
        Use short, specific queries with key terms. If the results do not answer
        the question, call this tool again with a reworded or narrower query.
        """
        hits = vector_store.similarity_search_with_score(query, k=k)
        # The artifact carries each passage's ID and score for the trace and the
        # citation check; the model sees only the tag and the text.
        docs = [with_scores(doc, vector_score=score) for doc, score in hits]
        if not docs:
            return "No matching passages found.", []
        return "\n\n---\n\n".join(format_hit(d) for d in docs), docs

    return search_pdfs
