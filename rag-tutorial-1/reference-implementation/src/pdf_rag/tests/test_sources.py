import json
from pathlib import Path

import pytest
from langchain_core.documents import Document
from langchain_core.messages import AIMessage, ToolMessage
from pydantic import ValidationError

from pdf_rag.sources import (
    Citation,
    CitedAnswer,
    check_citations,
    citation_tag,
    describe_hit,
    format_sources,
    passages_in,
    pdf_link,
    with_scores,
)

POLICY = Document(
    id="policy.pdf:p2:c0",
    page_content="Refunds are issued within **5 business days**.",
    metadata={"source_file": "policy.pdf", "page": 2},
)
MSA = Document(
    id="msa.pdf:p14:c1",
    page_content="Either party may terminate with 60 days' notice.",
    metadata={"source_file": "msa.pdf", "page": 14},
)


def cite(file: str, page: int, quote: str) -> Citation:
    return Citation(source_file=file, page=page, quote=quote)


# --- The structured answer ---------------------------------------------------


def test_tag_shows_an_unknown_page_instead_of_dropping_it() -> None:
    doc = Document(page_content="x", metadata={"source_file": "a.pdf"})

    assert citation_tag(doc) == "[a.pdf p.?]"


def test_answer_whose_tags_match_its_citations_is_accepted() -> None:
    answer = CitedAnswer(
        answer="Refunds take 5 days [policy.pdf p.2].",
        citations=[cite("policy.pdf", 2, "5 business days")],
    )

    assert answer.citations[0].tag == "[policy.pdf p.2]"


@pytest.mark.parametrize(
    ("text", "error"),
    [
        ("Notice is 60 days [msa.pdf p.14-15].", "one page per tag"),
        ("Notice is 60 days [msa.pdf, page 14].", "one page per tag"),
        ("Notice is 60 days [msa.pdf p.14] [msa.pdf p.15].", "Add a citations entry"),
        ("Notice is 60 days.", "Put these tags in the answer"),
    ],
)
def test_answer_whose_tags_and_citations_disagree_is_rejected(text: str, error: str) -> None:
    with pytest.raises(ValidationError, match=error):
        CitedAnswer(answer=text, citations=[cite("msa.pdf", 14, "60 days' notice")])


@pytest.mark.parametrize(
    "bad",
    [
        {"source_file": "msa.pdf", "page": 0, "quote": "60 days"},
        {"source_file": "msa.docx", "page": 1, "quote": "60 days"},
        {"source_file": "msa.pdf", "page": 1, "quote": "  "},
    ],
)
def test_bad_citations_are_rejected(bad: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        Citation.model_validate(bad)


def test_answer_without_citations_is_valid() -> None:
    assert CitedAnswer(answer="Hello! Ask me about your PDFs.").citations == []


def test_brackets_without_a_pdf_are_not_citations() -> None:
    assert CitedAnswer(answer="Fees apply [see below] [1].").citations == []


# --- The citation check -------------------------------------------------------


def test_citations_are_checked_against_retrieved_passages() -> None:
    answer = CitedAnswer(
        answer="Refunds take 5 days [policy.pdf p.2]. Notice is 60 days [msa.pdf p.15].",
        citations=[cite("policy.pdf", 2, "5 business days"), cite("msa.pdf", 15, "60 days")],
    )

    checked = check_citations(answer, [POLICY, MSA])

    assert [(c.tag, c.status) for c in checked] == [
        ("[policy.pdf p.2]", "verified"),  # Markdown ** around the quote doesn't matter
        ("[msa.pdf p.15]", "not_retrieved"),  # p.14 was retrieved, p.15 was not
    ]
    assert checked[0].passages == [POLICY]


def test_a_quote_missing_from_the_cited_page_is_flagged() -> None:
    answer = CitedAnswer(
        answer="Notice is 90 days [msa.pdf p.14].",
        citations=[cite("msa.pdf", 14, "90 days' notice")],
    )

    (checked,) = check_citations(answer, [MSA])

    assert checked.status == "quote_not_found"
    assert [(q.quote, q.found) for q in checked.quotes] == [("90 days' notice", False)]


def test_case_and_spacing_differences_still_verify() -> None:
    answer = CitedAnswer(
        answer="Refunds take 5 days [Policy.PDF  p.2].",
        citations=[cite("Policy.PDF", 2, "within 5 business days")],
    )

    assert check_citations(answer, [POLICY])[0].status == "verified"


def test_each_cited_page_and_passage_is_listed_once() -> None:
    same_page = Document(
        id="msa.pdf:p14:c2", page_content="Notice must be in writing.", metadata=MSA.metadata
    )
    answer = CitedAnswer(
        answer="60 days [msa.pdf p.14], in writing [msa.pdf p.14].",
        citations=[cite("msa.pdf", 14, "60 days' notice"), cite("msa.pdf", 14, "in writing")],
    )

    # MSA came back from two searches; same_page is another chunk of page 14.
    checked = check_citations(answer, [MSA, MSA, same_page])

    assert len(checked) == 1
    assert [d.id for d in checked[0].passages] == ["msa.pdf:p14:c1", "msa.pdf:p14:c2"]
    assert [q.found for q in checked[0].quotes] == [True, True]
    assert checked[0].status == "verified"


def test_checked_sources_serialize_to_json_with_their_status() -> None:
    answer = CitedAnswer(
        answer="5 days [policy.pdf p.2].", citations=[cite("policy.pdf", 2, "5 business days")]
    )

    data = json.loads(check_citations(answer, [POLICY])[0].model_dump_json())

    assert data["status"] == "verified"
    assert data["passages"][0]["id"] == "policy.pdf:p2:c0"


# --- What people see ----------------------------------------------------------


def test_sources_list_links_quotes_and_warns(tmp_path: Path) -> None:
    answer = CitedAnswer(
        answer="A [policy.pdf p.2]. B [msa.pdf p.14]. C [ghost.pdf p.1].",
        citations=[
            cite("policy.pdf", 2, "5 business days"),
            cite("msa.pdf", 14, "90 days"),
            cite("ghost.pdf", 1, "anything"),
        ],
    )

    text = format_sources(check_citations(answer, [POLICY, MSA]), tmp_path)

    assert f"  [policy.pdf p.2]  {(tmp_path / 'policy.pdf').as_uri()}#page=2" in text
    assert 'policy.pdf:p2:c0: "Refunds are issued within **5 business days**."' in text
    assert '✓ quote found: "5 business days"' in text
    assert "? [msa.pdf p.14]" in text
    assert '✗ quote not found on this page: "90 days"' in text
    assert "! [ghost.pdf p.1] matches no passage retrieved" in text


def test_answer_without_citations_says_so(tmp_path: Path) -> None:
    assert format_sources([], tmp_path) == "Sources: none cited."


def test_link_escapes_spaces_in_file_names(tmp_path: Path) -> None:
    doc = Document(page_content="x", metadata={"source_file": "Q3 report.pdf", "page": 4})

    assert pdf_link(doc, tmp_path).endswith("/Q3%20report.pdf#page=4")


def test_trace_line_shows_tag_scores_and_id() -> None:
    hit = with_scores(MSA, vector_score=0.8123)

    assert describe_hit(1, hit) == "1. [msa.pdf p.14]  vector_score=0.812  id=msa.pdf:p14:c1"
    assert "vector_score" not in MSA.metadata  # the stored passage is unchanged


def test_passages_from_earlier_turns_come_back_as_documents() -> None:
    # The checkpointer returns earlier turns' artifacts as plain dicts.
    messages = [
        AIMessage("", tool_calls=[{"name": "search_pdfs", "args": {}, "id": "c1"}]),
        ToolMessage("...", tool_call_id="c1", artifact=[POLICY.model_dump()]),
    ]

    assert passages_in(messages) == [POLICY]
