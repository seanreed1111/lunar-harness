"""Tests for the main module."""

from src.main import greet


def test_greet_default() -> None:
    """Test greet with default argument."""
    assert greet() == "Hello, World!"


def test_greet_with_name() -> None:
    """Test greet with a custom name."""
    assert greet("Alice") == "Hello, Alice!"


def test_greet_empty_string() -> None:
    """Test greet with empty string."""
    assert greet("") == "Hello, !"
