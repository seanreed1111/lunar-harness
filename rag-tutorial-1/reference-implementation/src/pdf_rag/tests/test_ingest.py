import hashlib
import json
from pathlib import Path

import pymupdf
import pytest
from langchain_core.documents import Document
from langchain_core.embeddings import DeterministicFakeEmbedding

from pdf_rag.config import Settings
from pdf_rag.ingest import PdfLoadError, build_index, load_pdf_pages, split_pages


def make_pdf(path: Path, *pages: str) -> None:
    pdf = pymupdf.open()
    for text in pages:
        pdf.new_page().insert_text((72, 72), text)
    pdf.save(path)


@pytest.fixture
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Replace the embeddings API with a local fake."""
    monkeypatch.setattr(
        "pdf_rag.ingest.make_embeddings", lambda settings: DeterministicFakeEmbedding(size=32)
    )


def test_pages_carry_clean_source_metadata_numbered_from_one(tmp_path: Path) -> None:
    make_pdf(tmp_path / "msa.pdf", "Termination clause.", "Clause 4.2: late fees.")
    make_pdf(tmp_path / "notes.pdf", "Meeting notes.")

    pages = load_pdf_pages(tmp_path)

    assert [(p.metadata["source_file"], p.metadata["page"]) for p in pages] == [
        ("msa.pdf", 1),
        ("msa.pdf", 2),
        ("notes.pdf", 1),
    ]
    digest = hashlib.sha256((tmp_path / "msa.pdf").read_bytes()).hexdigest()
    assert pages[1].metadata == {
        "source_file": "msa.pdf",
        "page": 2,
        "total_pages": 2,
        "file_sha256": digest,
    }
    assert "late fees" in pages[1].page_content


def test_only_pdf_files_directly_in_the_folder_are_read(tmp_path: Path) -> None:
    make_pdf(tmp_path / "a.pdf", "Kept.")
    (tmp_path / "notes.txt").write_text("ignored")
    (tmp_path / "old").mkdir()
    make_pdf(tmp_path / "old" / "b.pdf", "Ignored.")

    assert [p.metadata["source_file"] for p in load_pdf_pages(tmp_path)] == ["a.pdf"]


def test_unreadable_pdf_is_named_in_the_error(tmp_path: Path) -> None:
    (tmp_path / "broken.pdf").write_bytes(b"this is not a pdf")

    with pytest.raises(PdfLoadError, match="broken.pdf"):
        load_pdf_pages(tmp_path)


def test_chunk_ids_are_readable_and_stable_across_rebuilds() -> None:
    meta = {"source_file": "msa.pdf", "page": 14, "total_pages": 20, "file_sha256": "a" * 64}
    pages = [
        Document(page_content="word " * 500, metadata=meta),
        Document(page_content="short", metadata={**meta, "page": 15}),
    ]

    first = split_pages(pages)
    again = split_pages([p.model_copy(deep=True) for p in pages])

    *p14, p15 = first
    assert len(p14) > 1
    assert [c.id for c in p14] == [f"msa.pdf:p14:c{i}" for i in range(len(p14))]
    assert p15.id == "msa.pdf:p15:c0"  # numbering restarts on each page
    assert [c.id for c in again] == [c.id for c in first]
    assert first[1].metadata["start_index"] > 0


def test_index_stores_ids_and_metadata_and_drops_deleted_pdfs(
    tmp_path: Path, offline: None
) -> None:
    pdfs = tmp_path / "pdfs"
    pdfs.mkdir()
    make_pdf(pdfs / "a.pdf", "Alpha.")
    make_pdf(pdfs / "b.pdf", "Beta.")
    settings = Settings(pdf_dir=pdfs, index_dir=tmp_path / "faiss")

    assert build_index(settings) == 2
    (pdfs / "b.pdf").unlink()
    assert build_index(settings) == 1

    records = json.loads((tmp_path / "faiss" / "docs.json").read_text())
    assert [r["id"] for r in records] == ["a.pdf:p1:c0"]
    assert records[0]["metadata"]["source_file"] == "a.pdf"


def test_failed_rebuild_keeps_the_old_index(tmp_path: Path, offline: None) -> None:
    pdfs = tmp_path / "pdfs"
    pdfs.mkdir()
    make_pdf(pdfs / "a.pdf", "Alpha.")
    settings = Settings(pdf_dir=pdfs, index_dir=tmp_path / "faiss")
    build_index(settings)
    (pdfs / "broken.pdf").write_bytes(b"not a pdf")

    with pytest.raises(PdfLoadError):
        build_index(settings)

    records = json.loads((tmp_path / "faiss" / "docs.json").read_text())
    assert [r["id"] for r in records] == ["a.pdf:p1:c0"]


def test_empty_folder_builds_an_empty_index(tmp_path: Path, offline: None) -> None:
    settings = Settings(pdf_dir=tmp_path, index_dir=tmp_path / "faiss")

    assert build_index(settings) == 0
