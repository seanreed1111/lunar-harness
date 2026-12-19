from pathlib import Path
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Settings(BaseModel):
    """Every setting in one place, checked when it is created."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    pdf_dir: Path = Path("data/pdfs")
    index_dir: Path = Path("data/faiss")
    chat_model: str = "anthropic:claude-sonnet-5-5"
    embedding_model: str = "text-embedding-3-large"
    chunk_size: int = Field(default=1000, gt=0)
    chunk_overlap: int = Field(default=200, ge=0)
    top_k: int = Field(default=4, ge=1, le=20)
    # LangGraph recursion limit: caps the tool-call loop, including retries
    # when the final answer fails validation.
    max_agent_steps: int = Field(default=12, ge=3)

    @model_validator(mode="after")
    def _overlap_is_smaller_than_chunk(self) -> Self:
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("chunk_overlap must be smaller than chunk_size")
        return self


SETTINGS = Settings()
