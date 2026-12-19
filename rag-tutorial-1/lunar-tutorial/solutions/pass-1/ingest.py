import hashlib
import shutil
from collections import Counter
from pathlib import Path

from langchain_core.documents import Document
from langchain_openai import OpenAIEmbeddings
from langchain_pymupdf4llm import PyMuPDF4LLMLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pydantic import ValidationError

from pdf_rag.config import SETTINGS, Settings
from pdf_rag.metadata import SourceMetadata
from pdf_rag.vectorstore import FaissVectorStore


class PdfLoadError(RuntimeError):
    """A PDF could not be read, or its pages gave invalid metadata."""


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_pdf_pages(pdf_dir: Path) -> list[Document]:
    """Load every PDF directly in pdf_dir as Markdown, one Document per page.

    Each page's metadata is replaced by a validated SourceMetadata. The loader's
    own fields are mostly empty strings and machine-specific paths.
    """
    pages: list[Document] = []
    for path in sorted(p for p in pdf_dir.glob("*.pdf") if p.is_file()):
        loader = PyMuPDF4LLMLoader(file_path=str(path), mode="page")
        try:
            file_pages = list(loader.lazy_load())
        except Exception as exc:  # the loader raises several types; name the file for all of them
            raise PdfLoadError(f"Could not read {path.name}: {exc}") from exc
        digest = file_sha256(path)
        for doc in file_pages:
            raw = doc.metadata
            try:
                meta = SourceMetadata(
                    source_file=path.name,
                    # PyMuPDF4LLM numbers pages from 0; people count from 1.
                    page=raw["page"] + 1,
                    total_pages=raw["total_pages"],
                    title=raw.get("title"),
                    file_sha256=digest,
                )
            except (KeyError, TypeError, ValidationError) as exc:
                raise PdfLoadError(f"Bad page metadata in {path.name}: {exc}") from exc
            pages.append(Document(page_content=doc.page_content, metadata=meta.as_dict()))
    return pages


def chunk_id(meta: SourceMetadata, n: int) -> str:
    """A readable ID: "msa.pdf:p14:c2" is the third chunk of page 14."""
    return f"{meta.source_file}:p{meta.page}:c{n}"


def split_pages(pages: list[Document], settings: Settings = SETTINGS) -> list[Document]:
    """Split pages into chunks with validated metadata and stable, readable IDs.

    The IDs stay the same across rebuilds while the PDF and the chunk settings
    don't change. Use them in bug reports, logs, and evaluation sets.
    """
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        add_start_index=True,  # records where each chunk starts within its page
    )
    per_page: Counter[tuple[str, int]] = Counter()
    chunks: list[Document] = []
    for chunk in splitter.split_documents(pages):
        meta = SourceMetadata.model_validate(chunk.metadata)
        key = (meta.source_file, meta.page)
        chunks.append(
            Document(
                id=chunk_id(meta, per_page[key]),
                page_content=chunk.page_content,
                metadata=meta.as_dict(),
            )
        )
        per_page[key] += 1
    return chunks


def make_embeddings(settings: Settings = SETTINGS) -> OpenAIEmbeddings:
    return OpenAIEmbeddings(model=settings.embedding_model)


def open_vector_store(settings: Settings = SETTINGS) -> FaissVectorStore:
    """Load the saved index. Returns an empty store if none has been built yet."""
    return FaissVectorStore.load(settings.index_dir, make_embeddings(settings))


def build_index(settings: Settings = SETTINGS) -> int:
    """Rebuild the vector store from scratch. Returns the number of chunks stored.

    Raises PdfLoadError, naming the file, if any PDF cannot be read.
    """
    # Read and embed everything in memory first. If a PDF is bad or an embedding
    # call fails, the old index on disk is left untouched.
    chunks = split_pages(load_pdf_pages(settings.pdf_dir), settings)
    store = FaissVectorStore(make_embeddings(settings))
    store.add_documents(chunks)
    if settings.index_dir.exists():
        shutil.rmtree(settings.index_dir)  # simple and safe: no stale or duplicate chunks
    store.save(settings.index_dir)
    return len(store)
