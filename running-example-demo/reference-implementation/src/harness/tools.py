"""Typed, read-only tools. Arguments and permissions are checked here, where the tool runs."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from functools import cache
from typing import Any

from pydantic import BaseModel
from rank_bm25 import BM25Okapi

from harness.data import CounterpartyRow, get_dataset
from harness.schemas import Evidence, LookupExposuresArgs, SearchPolicyArgs, ToolResult


class ToolError(Exception):
    """A tool could not run. `unresolved=True` means the question is unanswerable, not broken."""

    def __init__(self, code: str, *, unresolved: bool = False) -> None:
        super().__init__(code)
        self.code = code
        self.unresolved = unresolved


class PermissionDenied(ToolError):
    def __init__(self) -> None:
        super().__init__("access_denied", unresolved=True)


UNIT_FACTORS = {"USD": 1, "USD_THOUSANDS": 1_000}


def normalize_usd(amount: float, unit: str) -> float:
    if unit not in UNIT_FACTORS:
        raise ToolError(f"unknown_unit:{unit}")
    return float(amount) * UNIT_FACTORS[unit]


def resolve_counterparty(name: str) -> CounterpartyRow:
    wanted = name.strip().casefold()
    matches = {r.cp_id: r for r in get_dataset().counterparties if r.name.casefold() == wanted}
    if not matches:
        raise ToolError("unknown_counterparty", unresolved=True)
    if len(matches) > 1:
        raise ToolError("ambiguous_counterparty", unresolved=True)
    return next(iter(matches.values()))


async def lookup_exposures(args: LookupExposuresArgs, user_id: str) -> ToolResult:
    ds = get_dataset()
    cp = resolve_counterparty(args.counterparty)
    if cp.desk not in ds.user_desks.get(user_id, frozenset()):
        raise PermissionDenied()
    as_of = args.as_of.isoformat()
    snapshot_id = ds.snapshots.get(as_of)
    if snapshot_id is None:
        return ToolResult(tool="lookup_exposures", finding="no_data")
    rows = [r for r in ds.exposures if r.cp_id == cp.cp_id and r.as_of == args.as_of]
    if not rows:
        return ToolResult(
            tool="lookup_exposures",
            finding="absent",
            evidence=[
                Evidence(
                    source_id=snapshot_id,
                    kind="snapshot",
                    text=f"Snapshot {as_of} is complete and has no rows for {cp.name}.",
                    source=ds.sources[snapshot_id],
                )
            ],
        )
    evidence = [
        Evidence(
            source_id=r.row_id,
            kind="exposure_row",
            text=f"{cp.name} as of {as_of}: {r.amount:,} {r.unit}",
            value_usd=normalize_usd(float(r.amount), r.unit),
            source=ds.sources[r.row_id],
        )
        for r in rows
    ]
    total = sum(e.value_usd or 0.0 for e in evidence)
    return ToolResult(
        tool="lookup_exposures",
        finding="found",
        evidence=evidence,
        computed={"total_usd": total, "as_of": as_of},
    )


@cache
def _bm25() -> BM25Okapi:
    return BM25Okapi([p.text.lower().split() for p in get_dataset().policies])


async def search_policy(args: SearchPolicyArgs, user_id: str) -> ToolResult:
    ds = get_dataset()
    policies = ds.policies
    scores = _bm25().get_scores(args.query.lower().split())
    ranked = sorted(zip(scores, policies, strict=True), key=lambda pair: pair[0], reverse=True)
    hits = [p for score, p in ranked[:2] if score > 0]
    if not hits:
        return ToolResult(tool="search_policy", finding="no_data")
    return ToolResult(
        tool="search_policy",
        finding="found",
        evidence=[
            Evidence(source_id=p.source_id, kind="policy_passage", text=p.text, source=ds.sources[p.source_id])
            for p in hits
        ],
    )


ToolFn = Callable[[Any, str], Awaitable[ToolResult]]

TOOLS: dict[str, tuple[type[BaseModel], ToolFn]] = {
    "lookup_exposures": (LookupExposuresArgs, lookup_exposures),
    "search_policy": (SearchPolicyArgs, search_policy),
}


async def execute_tool(name: str, raw_args: dict[str, Any], user_id: str) -> ToolResult:
    if name not in TOOLS:
        raise ToolError(f"tool_not_allowed:{name}")
    args_model, fn = TOOLS[name]
    args = args_model.model_validate(raw_args)
    return await fn(args, user_id)
