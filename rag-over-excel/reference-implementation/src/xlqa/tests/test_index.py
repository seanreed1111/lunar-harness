"""Slice 5: the index. Versions, hidden scratch sheets, names, conflicts and the catalog."""

import shutil
from pathlib import Path
from typing import Any

import pytest
from pydantic import TypeAdapter

from xlqa.index import Index, build_index, card_text, catalog, conflicts_for, family_of, normalize_name, report
from xlqa.schemas import AggregateCall, LookupCall, ToolCall
from xlqa.workbook import default_data_dir

Q3 = "loan_tape_2026Q3_FINAL.xlsx"


@pytest.fixture(scope="module")
def index() -> Index:
    return build_index(default_data_dir())


def test_report_counts_and_skips(index: Index) -> None:
    rep = report(index)
    assert (rep.files, rep.sheets, rep.tables) == (6, 14, 16)
    assert rep.superseded_files == ["loan_tape_2026Q3_draft.xlsx"]
    assert [(s.file, s.sheet, s.reason) for s in rep.skipped] == [
        (Q3, "Q2 working (do not use)", "hidden scratch sheet")
    ]


def test_table_ids_are_stable_and_ordered(index: Index) -> None:
    assert [t.table_id for t in index.tables] == [f"T{i}" for i in range(1, 17)]
    assert index.table_id_for_key(f"{Q3}|Loan Tape|A5") == "T9"
    again = build_index(default_data_dir())
    assert again.index_id == index.index_id
    assert [t.table.key for t in again.tables] == [t.table.key for t in index.tables]


def test_version_families() -> None:
    assert family_of("loan_tape_2026Q3_FINAL.xlsx") == ("loan_tape_2026q3", "final")
    assert family_of("loan_tape_2026Q3_draft.xlsx") == ("loan_tape_2026q3", "draft")
    assert family_of("model_v3.xlsx") == ("model", "v3")
    assert family_of("loan_tape_2026Q2.xlsx") == ("loan_tape_2026q2", None)


def test_file_metadata(index: Index) -> None:
    info = index.file_info(Q3)
    assert info.as_of is not None and info.as_of.isoformat() == "2026-09-30"
    assert info.version_role == "governing" and len(info.sha256) == 64
    assert index.file_info("covenant_compliance_tracker.xlsx").as_of is None


def test_names_are_normalized_for_matching() -> None:
    assert normalize_name("Ironclad Fabrication, Inc.") == normalize_name("Ironclad Fabrication Inc.")
    assert normalize_name("Quarry Ridge Aggregates, LP") == "quarry ridge aggregates"
    assert normalize_name("Summit Hydraulic Systems Corp.") == "summit hydraulic systems"


def test_a_superseded_draft_value_is_reported_as_a_conflict(index: Index) -> None:
    t9 = index.get("T9")
    assert t9 is not None
    g6 = next(r for r in t9.rows if r.row == 6).cells["G"]
    conflicts = conflicts_for(index, t9, g6.ref)
    assert [(c.label, c.display, c.version_role) for c in conflicts] == [
        ("loan_tape_2026Q3_draft.xlsx 'Loan Tape'!G6", "82,000", "superseded")
    ]
    h10 = next(r for r in t9.rows if r.row == 10).cells["H"]
    assert conflicts_for(index, t9, h10.ref) == []


def test_the_catalog_never_offers_superseded_tables(index: Index) -> None:
    superseded = {t.table_id for t in index.tables if t.table.file == "loan_tape_2026Q3_draft.xlsx"}
    assert superseded == {"T13", "T14", "T15", "T16"}
    for question in ("Northwind funded balance", "loan tape draft", "watch list rating"):
        assert not set(catalog(index, question, k=16)) & superseded


def test_cards_show_units_hidden_columns_and_values(index: Index) -> None:
    card = card_text(index, "T9")
    assert card.startswith(f"[T9] {Q3} / sheet 'Loan Tape' (long table)")
    assert "G: Funded ($000) [USD]" in card and "L: PM Notes [text] (hidden)" in card
    assert "values of C (Sector): " in card and "Industrials" in card
    assert "as of: 2026-09-30" in card


def test_catalog_recall_on_the_answer_key(index: Index, answer_key: list[dict[str, Any]]) -> None:
    """Measured, not assumed: every table the answer key needs is in the top 8 for its question."""
    adapter: TypeAdapter[Any] = TypeAdapter(ToolCall)
    for case in answer_key:
        needed = set()
        for raw in case["reference_plan"]:
            if "table" in raw:
                call = adapter.validate_python({**{k: v for k, v in raw.items() if k != "table"},
                                                "table_id": index.table_id_for_key(raw["table"])})
                assert isinstance(call, LookupCall | AggregateCall)
                needed.add(call.table_id)
        assert needed <= set(catalog(index, case["question"])), case["id"]


def test_an_empty_folder_gives_an_empty_index(tmp_path: Path) -> None:
    idx = build_index(tmp_path)
    assert idx.tables == [] and idx.files == [] and catalog(idx, "anything") == []


def test_a_broken_workbook_is_skipped_and_named(tmp_path: Path) -> None:
    shutil.copy(default_data_dir() / Q3, tmp_path / Q3)
    (tmp_path / "broken.xlsx").write_bytes(b"not a workbook")
    idx = build_index(tmp_path)
    assert [f.file for f in idx.files] == [Q3]
    assert idx.skipped[0].file == "broken.xlsx" and "cannot read broken.xlsx" in idx.skipped[0].reason
