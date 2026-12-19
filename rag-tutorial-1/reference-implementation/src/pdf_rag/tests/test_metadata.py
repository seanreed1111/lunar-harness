from typing import Any

import pytest
from pydantic import ValidationError

from pdf_rag.metadata import SourceMetadata

GOOD: dict[str, Any] = {
    "source_file": "msa.pdf",
    "page": 2,
    "total_pages": 3,
    "file_sha256": "a" * 64,
}


def test_valid_metadata_keeps_only_set_fields() -> None:
    meta = SourceMetadata(**GOOD, title="")

    assert meta.title is None  # loaders often give "" for a missing title
    assert meta.as_dict() == GOOD


@pytest.mark.parametrize(
    "change",
    [
        {"page": 0},  # the loader's 0-based number, not converted
        {"page": 4},  # past the last page
        {"source_file": "data/pdfs/msa.pdf"},  # a path, not a file name
        {"source_file": "msa.docx"},
        {"file_sha256": "not-a-hash"},
        {"start_index": -1},
        {"file_path": "/home/me/msa.pdf"},  # unknown fields are rejected, not stored
    ],
)
def test_bad_metadata_is_rejected(change: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        SourceMetadata.model_validate({**GOOD, **change})
