from typing import Annotated, Any, Self

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, model_validator


def _empty_to_none(value: object) -> object:
    return None if value == "" else value


class SourceMetadata(BaseModel):
    """The metadata stored with every indexed passage.

    Every citation is built from these fields, so they are validated at ingest:
    a bad value stops the rebuild instead of producing a wrong citation later.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    # A file name, not a path, so the index does not depend on where it was built.
    source_file: str = Field(pattern=r"(?i)^[^/\\]+\.pdf$")
    # Counted from 1, like a PDF viewer.
    page: int = Field(ge=1)
    total_pages: int = Field(ge=1)
    title: Annotated[str | None, BeforeValidator(_empty_to_none)] = None
    # Identifies the exact version of the file a passage came from.
    file_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    # Where the chunk starts within its page; set by the splitter.
    start_index: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def _page_is_within_the_file(self) -> Self:
        if self.page > self.total_pages:
            raise ValueError(f"page {self.page} is past the last page ({self.total_pages})")
        return self

    def as_dict(self) -> dict[str, Any]:
        """Plain metadata for a LangChain Document; unset fields are left out."""
        return self.model_dump(exclude_none=True)
