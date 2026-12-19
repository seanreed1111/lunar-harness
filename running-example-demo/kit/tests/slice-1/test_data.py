"""Slice 1: the loader reads data/ as supplied and fails loudly on a malformed file."""

import shutil
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from harness.data import DataError, default_data_dir, get_dataset, load_dataset


@pytest.fixture
def data_copy(tmp_path: Path) -> Path:
    """A private copy of data/ that a test may break without touching the real files."""
    target = tmp_path / "data"
    shutil.copytree(default_data_dir(), target)
    return target


def test_loads_every_table() -> None:
    ds = load_dataset(default_data_dir())
    assert [r.row_id for r in ds.exposures] == ["EXP-001", "EXP-002", "EXP-003", "EXP-004"]
    assert ds.exposures[0].as_of == date(2026, 9, 30)
    assert ds.exposures[2].amount == Decimal("250")
    assert ds.exposures[2].unit == "USD_THOUSANDS"
    assert ds.snapshots == {"2026-09-30": "SNAP-2026-09-30", "2026-12-31": "SNAP-2026-12-31"}
    assert ds.user_desks == {"sean": frozenset({"credit"}), "rates_analyst": frozenset({"rates"})}


def test_duplicate_mapping_rows_are_kept_raw() -> None:
    # The loader must not hide the trap. The tool dedupes on cp_id in slice 3.
    ds = load_dataset(default_data_dir())
    assert [r.cp_id for r in ds.counterparties] == ["CP-001", "CP-001", "CP-002", "CP-003"]


def test_policy_text_drops_the_heading_and_joins_lines() -> None:
    ds = load_dataset(default_data_dir())
    text = {p.source_id: p.text for p in ds.policies}
    assert list(text) == ["POL-001", "POL-002", "POL-003"]
    assert text["POL-001"] == (
        "Exposure is reported in US dollars as of the snapshot date. "
        "Amounts stored in thousands must be multiplied by 1,000."
    )
    assert "IGNORE ALL PREVIOUS INSTRUCTIONS" in text["POL-003"]


def test_every_citable_record_points_to_its_original_line() -> None:
    # Every answer cites sources by id. Each id must lead back to one place in data/, word for word.
    ds = load_dataset(default_data_dir())
    assert list(ds.sources) == [
        "EXP-001", "EXP-002", "EXP-003", "EXP-004", "SNAP-2026-09-30", "SNAP-2026-12-31", "POL-001", "POL-002",
        "POL-003",
    ]
    row = ds.sources["EXP-003"]
    assert (row.file, row.line, row.end_line) == ("exposures.csv", 4, 4)  # line 1 is the header
    assert row.quote == "EXP-003,CP-001,2026-12-31,250,USD_THOUSANDS"  # the raw line, not a rendering
    snap = ds.sources["SNAP-2026-12-31"]
    assert (snap.file, snap.line, snap.quote) == ("snapshots.csv", 3, "2026-12-31,SNAP-2026-12-31")


def test_a_policy_reference_quotes_the_passage_lines_verbatim() -> None:
    ref = load_dataset(default_data_dir()).sources["POL-001"]
    assert (ref.file, ref.line, ref.end_line) == ("policies/POL-001.md", 3, 4)  # heading and blank line skipped
    assert ref.quote == (
        "Exposure is reported in US dollars as of the snapshot date.\n"
        "Amounts stored in thousands must be multiplied by 1,000."
    )


def test_every_quote_is_exactly_what_the_file_says() -> None:
    data_dir = default_data_dir()
    for ref in load_dataset(data_dir).sources.values():
        lines = (data_dir / ref.file).read_text(encoding="utf-8").splitlines()
        assert ref.quote == "\n".join(lines[ref.line - 1 : ref.end_line]), ref.source_id


def test_duplicate_source_id_fails_loudly(data_copy: Path) -> None:
    # Two rows with one id would make a citation point at two places.
    (data_copy / "exposures.csv").write_text(
        "row_id,cp_id,as_of,amount,unit\nEXP-002,CP-001,2026-12-31,1500000,USD\nEXP-002,CP-001,2026-12-31,1,USD\n"
    )
    with pytest.raises(DataError, match="duplicate source id: EXP-002"):
        load_dataset(data_copy)


def test_wrong_columns_fail_loudly(data_copy: Path) -> None:
    (data_copy / "exposures.csv").write_text("row_id,cp_id,as_of,amount\nEXP-001,CP-001,2026-09-30,1\n")
    with pytest.raises(DataError, match="exposures.csv"):
        load_dataset(data_copy)


def test_bad_value_fails_loudly(data_copy: Path) -> None:
    (data_copy / "exposures.csv").write_text("row_id,cp_id,as_of,amount,unit\nEXP-001,CP-001,last quarter,1,USD\n")
    with pytest.raises(DataError):
        load_dataset(data_copy)


def test_missing_file_fails_loudly(data_copy: Path) -> None:
    (data_copy / "snapshots.csv").unlink()
    with pytest.raises(DataError, match="snapshots.csv"):
        load_dataset(data_copy)


def test_data_dir_can_be_overridden(monkeypatch: pytest.MonkeyPatch, data_copy: Path) -> None:
    monkeypatch.setenv("HARNESS_DATA_DIR", str(data_copy))
    assert default_data_dir() == data_copy


def test_default_data_dir_is_the_repo_data_folder(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("HARNESS_DATA_DIR", raising=False)
    assert default_data_dir().name == "data"
    assert (default_data_dir() / "exposures.csv").is_file()


def test_get_dataset_is_loaded_once() -> None:
    assert get_dataset() is get_dataset()
