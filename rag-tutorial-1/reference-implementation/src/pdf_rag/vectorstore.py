import json
import uuid
from collections.abc import Iterable
from pathlib import Path
from typing import Any, Self, override

import faiss
import numpy as np
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.vectorstores import VectorStore

INDEX_FILE = "index.faiss"
DOCS_FILE = "docs.json"


class FaissVectorStore(VectorStore):
    """A small FAISS-backed vector store, saved as two plain files.

    Vectors are L2-normalized and searched by inner product, which ranks
    results by cosine similarity. The FAISS index is created on the first
    add, so the embedding dimension never has to be configured.
    """

    def __init__(
        self,
        embedding: Embeddings,
        index: faiss.Index | None = None,
        docs: list[Document] | None = None,
    ) -> None:
        self._embedding = embedding
        self._index = index
        self._docs: list[Document] = docs if docs is not None else []  # row i <-> vector i

    @property
    @override
    def embeddings(self) -> Embeddings:
        return self._embedding

    def __len__(self) -> int:
        return len(self._docs)

    @staticmethod
    def _as_unit_vectors(vectors: list[list[float]]) -> np.ndarray:
        array = np.asarray(vectors, dtype="float32")
        faiss.normalize_L2(array)
        return array

    @override
    def add_texts(
        self,
        texts: Iterable[str],
        metadatas: list[dict[str, Any]] | None = None,
        *,
        ids: list[str] | None = None,
        **kwargs: Any,
    ) -> list[str]:
        texts = list(texts)
        if not texts:
            return []
        metadatas = metadatas if metadatas is not None else [{} for _ in texts]
        ids = ids if ids is not None else [str(uuid.uuid4()) for _ in texts]
        vectors = self._as_unit_vectors(self._embedding.embed_documents(texts))
        if self._index is None:
            self._index = faiss.IndexFlatIP(vectors.shape[1])
        self._index.add(vectors)
        self._docs.extend(
            Document(id=doc_id, page_content=text, metadata=meta)
            for doc_id, text, meta in zip(ids, texts, metadatas, strict=True)
        )
        return ids

    @override
    def similarity_search_with_score(
        self, query: str, k: int = 4, **kwargs: Any
    ) -> list[tuple[Document, float]]:
        """Top-k passages with their cosine similarity (higher is closer)."""
        if self._index is None or self._index.ntotal == 0:
            return []
        query_vector = self._as_unit_vectors([self._embedding.embed_query(query)])
        scores, positions = self._index.search(query_vector, min(k, self._index.ntotal))
        return [
            (self._docs[int(i)], float(score))
            for score, i in zip(scores[0], positions[0], strict=True)
            if i != -1
        ]

    @override
    def similarity_search(self, query: str, k: int = 4, **kwargs: Any) -> list[Document]:
        return [doc for doc, _ in self.similarity_search_with_score(query, k)]

    @classmethod
    @override
    def from_texts(
        cls,
        texts: list[str],
        embedding: Embeddings,
        metadatas: list[dict[str, Any]] | None = None,
        *,
        ids: list[str] | None = None,
        **kwargs: Any,
    ) -> Self:
        store = cls(embedding)
        store.add_texts(texts, metadatas, ids=ids)
        return store

    def save(self, folder: Path) -> None:
        """Write the index and documents to folder (created if missing)."""
        folder.mkdir(parents=True, exist_ok=True)
        if self._index is not None:
            faiss.write_index(self._index, str(folder / INDEX_FILE))
        records = [
            {"id": d.id, "page_content": d.page_content, "metadata": d.metadata}
            for d in self._docs
        ]
        # default=str keeps saving from failing on unusual metadata values.
        (folder / DOCS_FILE).write_text(json.dumps(records, default=str), encoding="utf-8")

    @classmethod
    def load(cls, folder: Path, embedding: Embeddings) -> Self:
        """Load a saved store. A missing folder gives an empty store."""
        docs_path = folder / DOCS_FILE
        if not docs_path.exists():
            return cls(embedding)
        records = json.loads(docs_path.read_text(encoding="utf-8"))
        docs = [Document(**record) for record in records]
        index_path = folder / INDEX_FILE
        index = faiss.read_index(str(index_path)) if index_path.exists() else None
        return cls(embedding, index=index, docs=docs)
