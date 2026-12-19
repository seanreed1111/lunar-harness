from pathlib import Path

from langchain_core.documents import Document
from langchain_core.embeddings import DeterministicFakeEmbedding

from pdf_rag.vectorstore import FaissVectorStore

EMBEDDING = DeterministicFakeEmbedding(size=64)


def test_empty_store_returns_no_results() -> None:
    assert FaissVectorStore(EMBEDDING).similarity_search("anything") == []


def test_missing_folder_loads_as_empty_store(tmp_path: Path) -> None:
    store = FaissVectorStore.load(tmp_path / "never-built", EMBEDDING)

    assert len(store) == 0
    assert store.similarity_search("anything") == []


def test_exact_text_ranks_first_and_k_larger_than_store_is_safe() -> None:
    store = FaissVectorStore(EMBEDDING)
    store.add_documents(
        [Document(page_content="alpha"), Document(page_content="beta")]
    )

    hits = store.similarity_search("beta", k=10)

    assert hits[0].page_content == "beta"
    assert len(hits) == 2


def test_save_and_load_round_trip_keeps_text_metadata_and_ids(tmp_path: Path) -> None:
    store = FaissVectorStore(EMBEDDING)
    ids = store.add_documents(
        [Document(page_content="Refunds take 5 days.", metadata={"source_file": "policy.pdf", "page": 2})]
    )
    store.save(tmp_path / "index")

    loaded = FaissVectorStore.load(tmp_path / "index", EMBEDDING)
    hit = loaded.similarity_search("Refunds take 5 days.", k=1)[0]

    assert hit.metadata == {"source_file": "policy.pdf", "page": 2}
    assert hit.id == ids[0]


def test_saving_an_empty_store_loads_back_empty(tmp_path: Path) -> None:
    FaissVectorStore(EMBEDDING).save(tmp_path / "index")

    loaded = FaissVectorStore.load(tmp_path / "index", EMBEDDING)

    assert len(loaded) == 0
    assert loaded.similarity_search("anything") == []
