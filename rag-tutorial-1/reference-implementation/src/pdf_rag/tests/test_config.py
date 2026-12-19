import pytest
from pydantic import ValidationError

from pdf_rag.config import Settings


def test_defaults_are_valid() -> None:
    settings = Settings()

    assert settings.top_k == 4
    assert settings.chunk_overlap < settings.chunk_size


@pytest.mark.parametrize(
    "bad",
    [
        {"chunk_size": 0},
        {"chunk_size": 100, "chunk_overlap": 100},
        {"top_k": 0},
        {"max_agent_steps": 1},
        {"tpo_k": 4},  # a typo is an error, not a silently ignored setting
    ],
)
def test_bad_settings_are_rejected(bad: dict[str, int]) -> None:
    with pytest.raises(ValidationError):
        Settings.model_validate(bad)


def test_settings_cannot_change_after_creation() -> None:
    with pytest.raises(ValidationError):
        Settings().top_k = 10  # ty: ignore[invalid-assignment]
