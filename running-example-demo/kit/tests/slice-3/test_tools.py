"""Slice 3: typed, read-only tools. Exact work and permission checks happen here, in code."""

import pytest
from pydantic import ValidationError

from harness.tools import TOOLS, ToolError, execute_tool, normalize_usd, resolve_counterparty


async def test_total_uses_correct_date_join_grain_and_units() -> None:
    result = await execute_tool("lookup_exposures", {"counterparty": "Acme Corp", "as_of": "2026-12-31"}, "sean")
    assert result.finding == "found"
    assert [ev.source_id for ev in result.evidence] == ["EXP-002", "EXP-003"]  # not EXP-001 (other date)
    assert result.computed["total_usd"] == 1_750_000.0  # 1.5m + 250k; a doubled join would give 3.5m
    assert result.computed["as_of"] == "2026-12-31"


async def test_original_values_stay_linked_to_normalized_ones() -> None:
    result = await execute_tool("lookup_exposures", {"counterparty": "Acme Corp", "as_of": "2026-12-31"}, "sean")
    row = result.evidence[1]
    assert row.text == "Acme Corp as of 2026-12-31: 250 USD_THOUSANDS"  # what the source says
    assert row.value_usd == 250_000.0  # what the harness computed from it
    assert result.evidence[0].text == "Acme Corp as of 2026-12-31: 1,500,000 USD"


async def test_every_evidence_item_carries_its_original_source() -> None:
    found = await execute_tool("lookup_exposures", {"counterparty": "Acme Corp", "as_of": "2026-12-31"}, "sean")
    refs = [ev.source for ev in found.evidence]
    assert [(r.file, r.line, r.quote) for r in refs if r is not None] == [
        ("exposures.csv", 3, "EXP-002,CP-001,2026-12-31,1500000,USD"),
        ("exposures.csv", 4, "EXP-003,CP-001,2026-12-31,250,USD_THOUSANDS"),
    ]
    absent = await execute_tool("lookup_exposures", {"counterparty": "Globex", "as_of": "2026-12-31"}, "sean")
    snap = absent.evidence[0].source
    assert snap is not None and (snap.file, snap.line) == ("snapshots.csv", 3)
    policy = await execute_tool("search_policy", {"query": "amounts stored in thousands"}, "sean")
    assert all(ev.source is not None and ev.source.source_id == ev.source_id for ev in policy.evidence)
    assert policy.evidence[0].source is not None and policy.evidence[0].source.file == "policies/POL-001.md"


def test_duplicate_mapping_rows_resolve_to_one_counterparty() -> None:
    cp = resolve_counterparty("  acme corp ")  # case and surrounding spaces do not matter
    assert cp.cp_id == "CP-001" and cp.desk == "credit"


async def test_complete_snapshot_with_no_rows_is_absence() -> None:
    result = await execute_tool("lookup_exposures", {"counterparty": "Globex", "as_of": "2026-12-31"}, "sean")
    assert result.finding == "absent"
    assert [ev.source_id for ev in result.evidence] == ["SNAP-2026-12-31"]
    assert result.evidence[0].kind == "snapshot"


async def test_missing_snapshot_is_no_data_not_zero() -> None:
    result = await execute_tool("lookup_exposures", {"counterparty": "Acme Corp", "as_of": "2026-06-30"}, "sean")
    assert result.finding == "no_data"
    assert result.evidence == [] and "total_usd" not in result.computed


async def test_permission_is_enforced_inside_the_tool() -> None:
    with pytest.raises(ToolError) as exc:
        await execute_tool("lookup_exposures", {"counterparty": "Initech", "as_of": "2026-12-31"}, "sean")
    assert exc.value.code == "access_denied" and exc.value.unresolved


async def test_the_right_desk_can_see_its_own_counterparty() -> None:
    result = await execute_tool(
        "lookup_exposures", {"counterparty": "Initech", "as_of": "2026-12-31"}, "rates_analyst"
    )
    assert result.computed["total_usd"] == 800_000.0


async def test_unknown_user_sees_nothing() -> None:
    with pytest.raises(ToolError, match="access_denied"):
        await execute_tool("lookup_exposures", {"counterparty": "Acme Corp", "as_of": "2026-12-31"}, "nobody")


async def test_unknown_counterparty_is_unresolved_not_an_error() -> None:
    with pytest.raises(ToolError) as exc:
        await execute_tool("lookup_exposures", {"counterparty": "Hooli", "as_of": "2026-12-31"}, "sean")
    assert exc.value.code == "unknown_counterparty" and exc.value.unresolved


async def test_tool_outside_allowlist_is_refused() -> None:
    with pytest.raises(ToolError, match="tool_not_allowed"):
        await execute_tool("delete_rows", {}, "sean")
    assert set(TOOLS) == {"lookup_exposures", "search_policy"}


async def test_bad_arguments_are_rejected_at_the_boundary() -> None:
    with pytest.raises(ValidationError):
        await execute_tool("lookup_exposures", {"counterparty": "Acme Corp", "as_of": "last quarter"}, "sean")
    with pytest.raises(ValidationError):
        await execute_tool(
            "lookup_exposures", {"counterparty": "Acme Corp", "as_of": "2026-12-31", "sql": "DROP"}, "sean"
        )


def test_unknown_unit_fails_loudly() -> None:
    with pytest.raises(ToolError, match="unknown_unit"):
        normalize_usd(5, "EUR")
    assert normalize_usd(250, "USD_THOUSANDS") == 250_000.0


async def test_policy_search_returns_source_ids() -> None:
    result = await execute_tool("search_policy", {"query": "amounts stored in thousands"}, "sean")
    assert result.finding == "found"
    assert result.evidence[0].source_id == "POL-001"
    assert len(result.evidence) <= 2


async def test_policy_search_with_no_match_is_no_data() -> None:
    result = await execute_tool("search_policy", {"query": "zebra migration"}, "sean")
    assert result.finding == "no_data" and result.evidence == []
