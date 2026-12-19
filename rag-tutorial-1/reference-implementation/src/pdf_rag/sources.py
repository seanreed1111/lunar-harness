import re
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Literal, Self

from langchain_core.documents import Document
from langchain_core.messages import BaseMessage, ToolMessage
from pydantic import BaseModel, ConfigDict, Field, computed_field, model_validator

# Anything in square brackets that names a PDF, well formed or not:
# "[a.pdf p.3]", "[a.pdf p.3-4]", "[a.pdf, page 3]".
ANY_PDF_REF = re.compile(r"\[[^\[\]\n]*?\.pdf\b[^\[\]\n]*\]", re.IGNORECASE)
# The only form a citation may take: one file and one page.
TAG = re.compile(r"\[\s*[^\[\]\n]+?\.pdf\s+p\.\d+\s*\]", re.IGNORECASE)


def citation_tag(doc: Document) -> str:
    """The tag shown with a passage and copied into answers, e.g. [handbook.pdf p.12]."""
    source = doc.metadata.get("source_file", "unknown")
    page = doc.metadata.get("page", "?")
    return f"[{source} p.{page}]"


def normalize_tag(tag: str) -> str:
    """Tags that differ only in letter case or spacing are the same tag."""
    return " ".join(tag.lower().split())


class Citation(BaseModel):
    """One source for a claim in the answer."""

    model_config = ConfigDict(frozen=True, str_strip_whitespace=True)

    source_file: str = Field(
        pattern=r"(?i)^[^/\\\[\]]+\.pdf$",
        description="The file name exactly as in the passage tag, e.g. handbook.pdf",
    )
    page: int = Field(ge=1, description="The page number from the passage tag")
    quote: str = Field(
        min_length=3,
        max_length=300,
        description="A few words copied exactly from that passage that support the claim",
    )

    @property
    def tag(self) -> str:
        return f"[{self.source_file} p.{self.page}]"


class CitedAnswer(BaseModel):
    """Your final answer to the user, with a citation for every claim."""

    answer: str = Field(
        min_length=1,
        description=(
            "The answer. After each claim, put the tag of the passage it comes from, "
            "e.g. [handbook.pdf p.12]. One page per tag."
        ),
    )
    citations: list[Citation] = Field(
        default_factory=list,
        description="One entry for each tag in the answer. Empty if the answer cites nothing.",
    )

    @model_validator(mode="after")
    def _tags_match_citations(self) -> Self:
        """Reject an answer whose tags and citations disagree.

        The agent sends the error back to the model, which fixes its answer, so
        a malformed or unlisted tag never reaches the user.
        """
        written = [m.group() for m in ANY_PDF_REF.finditer(self.answer)]
        if malformed := [t for t in written if not TAG.fullmatch(t)]:
            raise ValueError(
                "Write each citation as [file.pdf p.N], one page per tag. "
                f"Rewrite: {', '.join(malformed)}"
            )
        in_text = {normalize_tag(t) for t in written}
        listed = {normalize_tag(c.tag) for c in self.citations}
        if unlisted := sorted(in_text - listed):
            raise ValueError(f"Add a citations entry, with a quote, for: {', '.join(unlisted)}")
        if unused := sorted(listed - in_text):
            raise ValueError(
                "Put these tags in the answer after the claims they support, or drop them "
                f"from citations: {', '.join(unused)}"
            )
        return self


def with_scores(doc: Document, **scores: float) -> Document:
    """A copy of doc with ranking scores added to its metadata.

    Stored Documents are shared between searches, so they are never changed.
    """
    return doc.model_copy(update={"metadata": {**doc.metadata, **scores}})


def scores_of(doc: Document) -> dict[str, float]:
    return {
        key: value
        for key, value in doc.metadata.items()
        if key.endswith("_score") and isinstance(value, float)
    }


def describe_hit(rank: int, doc: Document) -> str:
    """One line for the trace: rank, citation tag, every *_score, chunk ID."""
    parts = [citation_tag(doc)]
    parts += [f"{key}={value:.3f}" for key, value in scores_of(doc).items()]
    parts.append(f"id={doc.id}")
    return f"{rank}. " + "  ".join(parts)


def passages_in(messages: Iterable[BaseMessage]) -> list[Document]:
    """Every passage the search tool returned in a conversation, in order.

    Artifacts from earlier turns come back from the checkpointer as plain
    dicts, so they are turned back into Documents here.
    """
    return [
        item if isinstance(item, Document) else Document.model_validate(item)
        for message in messages
        if isinstance(message, ToolMessage)
        for item in (message.artifact or [])
    ]


def _words(text: str) -> str:
    """Text reduced to lowercase words, so Markdown and line breaks don't matter."""
    letters = "".join(ch if ch.isalnum() else " " for ch in text.casefold())
    return " ".join(letters.split())


class QuoteCheck(BaseModel):
    quote: str
    found: bool


class CheckedSource(BaseModel):
    """One distinct cited page, checked against the passages retrieved so far."""

    tag: str  # as the first citation of this page wrote it
    passages: list[Document]  # retrieved passages from this page; empty if none
    quotes: list[QuoteCheck]

    @computed_field
    @property
    def status(self) -> Literal["verified", "quote_not_found", "not_retrieved"]:
        if not self.passages:
            return "not_retrieved"
        if all(q.found for q in self.quotes):
            return "verified"
        return "quote_not_found"


def check_citations(answer: CitedAnswer, retrieved: Iterable[Document]) -> list[CheckedSource]:
    """Check each cited page, in order of first use, against the retrieved passages.

    A page is verified when a retrieved passage carries its tag and every quote
    given for it appears in one of that page's passages.
    """
    by_tag: dict[str, dict[str, Document]] = {}
    for doc in retrieved:
        # The same chunk can come back from several searches; keep it once.
        by_tag.setdefault(normalize_tag(citation_tag(doc)), {}).setdefault(
            doc.id or doc.page_content, doc
        )
    checked: dict[str, CheckedSource] = {}
    for citation in answer.citations:
        key = normalize_tag(citation.tag)
        if key not in checked:
            passages = list(by_tag.get(key, {}).values())
            checked[key] = CheckedSource(tag=citation.tag, passages=passages, quotes=[])
        source = checked[key]
        found = any(_words(citation.quote) in _words(d.page_content) for d in source.passages)
        if citation.quote not in [q.quote for q in source.quotes]:
            source.quotes.append(QuoteCheck(quote=citation.quote, found=found))
    return list(checked.values())


def excerpt(doc: Document, width: int = 100) -> str:
    """The start of a passage on one line, for a quick look at what was cited."""
    text = " ".join(doc.page_content.split())
    return text if len(text) <= width else text[: width - 1].rstrip() + "…"


def pdf_link(doc: Document, pdf_dir: Path) -> str:
    """A file:// link that opens the PDF at the cited page.

    Browsers and most PDF viewers honour #page=N. Many terminals make the
    link clickable.
    """
    source = str(doc.metadata.get("source_file", "unknown"))
    uri = (pdf_dir / source).resolve().as_uri()
    page = doc.metadata.get("page")
    return f"{uri}#page={page}" if isinstance(page, int) else uri


def format_sources(checked: Sequence[CheckedSource], pdf_dir: Path) -> str:
    """The sources list printed under an answer."""
    if not checked:
        return "Sources: none cited."
    lines = ["Sources:"]
    for source in checked:
        if source.status == "not_retrieved":
            lines.append(
                f"  ! {source.tag} matches no passage retrieved in this conversation. "
                "Check it before relying on it."
            )
            continue
        mark = "  " if source.status == "verified" else "? "
        lines.append(f"  {mark}{source.tag}  {pdf_link(source.passages[0], pdf_dir)}")
        lines += [f'      {doc.id}: "{excerpt(doc)}"' for doc in source.passages]
        for q in source.quotes:
            if q.found:
                lines.append(f'      ✓ quote found: "{q.quote}"')
            else:
                lines.append(
                    f'      ✗ quote not found on this page: "{q.quote}". '
                    "Check it before relying on it."
                )
    return "\n".join(lines)
