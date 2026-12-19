"""Retrieval module for searching documents based on query similarity."""

import re
import string
from collections import Counter
from typing import Any


def _tokenize(text: str) -> set[str]:
    """Tokenize text: lowercase and split on anything that is not an ASCII letter or digit."""
    # Remove all non-ASCII letters/digits, then split on whitespace
    cleaned = re.sub(r'[^a-zA-Z0-9\s]', '', text)
    # Split on whitespace and filter out empty strings
    tokens = [token.lower() for token in cleaned.split() if token]
    return set(tokens)


def retrieve(
    query: str, docs: list[str | dict[str, Any]], k: int = 3
) -> list[tuple[str | dict[str, Any], int]]:
    """
    Retrieve the top k documents whose text shares the most words with the query.

    Args:
        query: The search query string.
        docs: List of document strings or dictionaries with 'text' key to search through.
        k: Number of top documents to return (default: 3).

    Returns:
        List of tuples containing (document, similarity_score) sorted by score descending.
        The similarity score is the count of distinct query tokens found in the document.
        Documents are returned as-is (strings or dictionaries).
    """
    # Handle k <= 0 case
    if k <= 0:
        return []

    # Tokenize the query
    query_tokens = _tokenize(query)

    # Calculate similarity scores for each document
    scored_docs = []
    for doc in docs:
        # Extract text from dict if needed
        doc_text = doc["text"] if isinstance(doc, dict) else doc
        doc_tokens = _tokenize(doc_text)

        # Count the number of distinct query tokens found in the document
        overlap = len(query_tokens & doc_tokens)
        scored_docs.append((doc, overlap))

    # Filter out docs with score 0
    scored_docs = [item for item in scored_docs if item[1] > 0]

    # Sort by score descending, then by doc id ascending for ties
    # For dict docs, use the 'id' field; for string docs, use their index
    def sort_key(item: tuple[str | dict[str, Any], int]) -> tuple[int, int]:
        doc, score = item
        if isinstance(doc, dict) and "id" in doc:
            doc_id = doc["id"]
        else:
            doc_id = docs.index(doc)
        return (-score, doc_id)

    scored_docs.sort(key=sort_key)

    # Return top k documents
    return scored_docs[:k]
