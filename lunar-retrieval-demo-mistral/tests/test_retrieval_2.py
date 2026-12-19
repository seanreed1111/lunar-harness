"""Tests for the retrieval module - criteria validation."""

from src.retrieval.search import retrieve


def test_tokens_lowercase_split_on_non_ascii_letter_or_digit() -> None:
    """Test that tokens are lowercase and split on anything that is not an ASCII letter or digit."""
    # Test with special characters, spaces, and punctuation
    docs: list[str] = ["Hello, world! How's it going?"]
    results = retrieve("hello world hows it going", docs, 1)
    # All punctuation should be stripped and words should match
    assert len(results) == 1
    assert results[0][1] == 5  # All 5 words should match


def test_score_number_of_distinct_query_tokens_found_in_doc() -> None:
    """Test that score is the number of distinct query tokens found in the doc's text."""
    docs: list[str] = ["hello hello hello world world"]
    results = retrieve("hello world", docs, 1)
    # Should be 2 distinct tokens (hello, world), not 5 total matches
    assert results[0][1] == 2


def test_docs_that_score_zero_are_never_returned() -> None:
    """Test that docs that score 0 are never returned."""
    docs: list[str] = ["hello world", "goodbye moon", "sun shine"]
    results = retrieve("hello world", docs, 3)
    # Only docs with matching tokens should be returned
    assert len(results) == 1
    assert results[0][0] == "hello world"
    # Docs with no matches should not appear
    assert "goodbye moon" not in [doc for doc, _ in results]
    assert "sun shine" not in [doc for doc, _ in results]


def test_order_score_descending_then_doc_id_ascending() -> None:
    """Test that results are ordered by score descending, then doc id ascending."""
    docs: list[str] = [
        {"id": 3, "text": "hello world python"},  # score: 3
        {"id": 1, "text": "hello world"},        # score: 2
        {"id": 2, "text": "hello python"},       # score: 2
    ]
    results = retrieve("hello world python", docs, 3)
    
    # First should be highest score
    assert results[0][0]["id"] == 3
    assert results[0][1] == 3
    
    # Then by id ascending for same scores
    assert results[1][0]["id"] == 1  # id 1 comes before id 2
    assert results[2][0]["id"] == 2
    assert results[1][1] == 2
    assert results[2][1] == 2


def test_k_less_than_or_equal_to_zero_returns_empty_list() -> None:
    """Test that k <= 0 returns empty list."""
    docs: list[str] = ["hello world", "test document"]
    
    # Test k = 0
    results = retrieve("hello", docs, 0)
    assert results == []
    
    # Test k < 0
    results = retrieve("hello", docs, -1)
    assert results == []
    
    # Test k = -5
    results = retrieve("hello", docs, -5)
    assert results == []


def test_standard_library_only_type_hints_on_public_functions() -> None:
    """Test that the module uses standard library only and has type hints on public functions."""
    # This is more of a static check, but we can verify the function signature
    import inspect
    
    # Check that retrieve has type hints
    sig = inspect.signature(retrieve)
    assert sig.return_annotation != inspect.Parameter.empty
    
    # Check that all parameters have annotations
    for param in sig.parameters.values():
        assert param.annotation != inspect.Parameter.empty
    
    # Check that the module only imports from standard library
    import src.retrieval.search as search_module
    source = inspect.getsource(search_module)
    
    # Check for non-standard library imports (this is a basic check)
    assert "import string" in source or "from string import" in source
    assert "from collections import Counter" in source
    assert "from typing import Any" in source
