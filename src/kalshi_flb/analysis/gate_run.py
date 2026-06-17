"""Orchestration for the Phase 2b kill gate: assemble + artifact (Module 6 core).

The importable core behind `scripts/run_gate.py`. `assemble` runs the full
consume pipeline (load -> enrich -> attach candles -> panel -> cost -> capacity)
on the on-disk data; `build_artifact` serializes the gate verdict, the
reliability summary, the decay signals, the audit chain, and the data provenance
into the committed JSON artifact. Neither pulls from the network.
"""

from __future__ import annotations

import hashlib
import tomllib
from datetime import timedelta
from pathlib import Path
from typing import Any

from kalshi_flb.analysis.candles import (
    CandleCoverageAudit,
    CandleRecord,
    attach_candles,
    load_candle_store,
)
from kalshi_flb.analysis.capacity import per_market_capacity
from kalshi_flb.analysis.cost import CostedRow, attach_returns
from kalshi_flb.analysis.enrich import enrich_population, load_series_map
from kalshi_flb.analysis.flb_surface import decay_signals, reliability_by_cell
from kalshi_flb.analysis.kill_gate import (
    Criterion1Result,
    Criterion2Result,
    Criterion3Result,
    GateVerdict,
)
from kalshi_flb.analysis.load import GATE_WINDOW, GatePopulation, load_gate_population
from kalshi_flb.analysis.panel import LEAD_GRID, CalibrationRow, build_panel
from kalshi_flb.fees import EFFECTIVE_DATE, Side

PRIMARY_LEAD_SECONDS = int(timedelta(days=3).total_seconds())

GATE_CAVEATS: tuple[str, ...] = (
    "maker fill is modeled at the candle mid (an upper bound); the non-fill haircut is deferred",
    "capacity is the volume-participation proxy only; order-book depth and the per-series "
    "position limit are deferred to Phase 3 (a proxy-driven kill is robust, a pass is provisional)",
    "the gate window (2023-2024) is the early-Kalshi regime: ~58 percent Weather, almost no "
    "Sports, Crypto/Financials excluded at pull; it differs in CATEGORY COMPOSITION, not only "
    "calendar time, from the reserved 2025-2026 validation window",
)


class GateAssemblyError(RuntimeError):
    """The population violated the gate window or the consume pipeline failed."""


def snapshot_id(snapshot_jsonl: Path) -> str:
    return snapshot_jsonl.parent.name


def _snapshot_sha_from_manifest(snapshot_jsonl: Path, manifest: Path) -> str:
    relname = snapshot_jsonl.parent.name
    if not manifest.exists():
        return "unknown"
    try:
        data = tomllib.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return "unknown"
    for snap in data.get("snapshot", []):
        if str(snap.get("relpath", "")).startswith(relname):
            return str(snap.get("sha256", "unknown"))
    return "unknown"


def _candles_fingerprint(store: dict[str, CandleRecord]) -> str:
    """Content hash of the consumed candle store, PRICE-SENSITIVE.

    Hashes each ticker's candle (ts, yes_bid, yes_ask) sequence, not just the
    candle count, because the candle close prices ARE the entry prices that drive
    every gate number. A re-pull that changed prices but kept the per-ticker count
    must produce a different fingerprint. Order-independent across tickers (sorted)
    and deterministic within a ticker (the store sorts candles by ts).
    """
    parts: list[str] = []
    for t in sorted(store):
        rec = store[t]
        if rec.is_error:
            parts.append(f"{t}=error")
            continue
        candle_repr = ";".join(
            f"{int(c.ts.timestamp())},{c.yes_bid},{c.yes_ask}" for c in rec.candles
        )
        parts.append(f"{t}={candle_repr}")
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()


def _file_sha(path: Path) -> str:
    if not path.exists():
        return "unknown"
    return hashlib.sha256(path.read_bytes()).hexdigest()


def assemble(
    snapshot_jsonl: Path,
    gate_jsonl: Path,
    series_map_path: Path,
    fill: Side = Side.MAKER,
) -> dict[str, Any]:
    """Run the full consume pipeline; return everything the gate and artifact need.

    Raises GateAssemblyError if the loaded population's max settlement exceeds the
    gate window (the third gate/validation fence layer).
    """
    population = load_gate_population(snapshot_jsonl)
    if population.max_settlement_epoch > GATE_WINDOW.max_ts:
        raise GateAssemblyError(
            "population max settlement exceeds the gate window; refusing to run"
        )
    series_map = load_series_map(series_map_path)
    enrichment, enr_audit = enrich_population(population.traded, series_map)

    store = load_candle_store(gate_jsonl)
    contracts, stats_map, coverage = attach_candles(population.traded, store)
    contracts_by_ticker = {c.ticker: c for c in contracts}

    rows, fill_audits = build_panel(contracts, enrichment, LEAD_GRID)
    rows_by_lead: dict[int, list[CalibrationRow]] = {}
    for r in rows:
        rows_by_lead.setdefault(r.lead_seconds, []).append(r)
    costed_by_lead: dict[int, list[CostedRow]] = {
        lead: attach_returns(lead_rows, contracts_by_ticker, fill)
        for lead, lead_rows in rows_by_lead.items()
    }

    caps_by_ticker = {
        c.ticker: per_market_capacity(
            c.ticker, stats_map.get(c.ticker, ()), c.open_time, c.close_time
        )
        for c in contracts
    }
    return {
        "population": population,
        "enrichment": enrichment,
        "enr_audit": enr_audit,
        "coverage": coverage,
        "fill_audits": fill_audits,
        "rows": rows,
        "rows_by_lead": rows_by_lead,
        "costed_by_lead": costed_by_lead,
        "caps_by_ticker": caps_by_ticker,
        "store": store,
        "fill": fill,
    }


def _c1_json(c: Criterion1Result | None) -> dict[str, Any] | None:
    if c is None:
        return None
    return {
        "net_mean": c.net_mean, "lower_bound_robust": c.lower_bound_robust,
        "lower_bound_bootstrap": c.lower_bound_bootstrap, "kill": c.kill,
        "agreement": c.agreement, "n_obs": c.n_obs, "n_clusters": c.n_clusters,
    }


def _c2_json(c: Criterion2Result | None) -> dict[str, Any] | None:
    if c is None:
        return None
    t = c.trend
    return {
        "slope": None if t is None else t.slope,
        "slope_se": None if t is None else t.slope_se,
        "p_value": None if t is None else t.p_value,
        "projected_value": None if t is None else t.projected_value,
        "slope_negative": c.slope_negative, "significant": c.significant,
        "projects_nonpositive_2yr": c.projects_nonpositive_2yr, "kill": c.kill,
    }


def _c3_json(c: Criterion3Result | None) -> dict[str, Any] | None:
    if c is None:
        return None
    return {
        "median_ceiling": c.median_ceiling, "frac_below_min_viable": c.frac_below_min_viable,
        "n_markets": c.summary.n_markets, "kill": c.kill,
        "depth_deferred": c.depth_deferred, "position_limit_deferred": c.position_limit_deferred,
    }


def _cell_json(cell: Any) -> dict[str, Any]:
    return {
        "group": None if cell.group is None else cell.group.value,
        "band": cell.band.value, "lead_seconds": cell.lead_seconds, "threshold": cell.threshold,
        "n_favorite_obs": cell.n_favorite_obs, "n_favorite_events": cell.n_favorite_events,
        "criterion1": _c1_json(cell.criterion1), "criterion2": _c2_json(cell.criterion2),
        "criterion3": _c3_json(cell.criterion3),
        "underpowered": cell.underpowered, "kill": cell.kill, "survives": cell.survives,
    }


def build_artifact(
    verdict: GateVerdict,
    bundle: dict[str, Any],
    *,
    snapshot_jsonl: Path,
    series_map_path: Path,
    manifest: Path,
) -> dict[str, Any]:
    """Serialize the gate verdict, reliability summary, decay, audits, provenance."""
    population: GatePopulation = bundle["population"]
    coverage: CandleCoverageAudit = bundle["coverage"]
    enr_audit = bundle["enr_audit"]
    rows = bundle["rows"]
    primary_rows = bundle["rows_by_lead"].get(PRIMARY_LEAD_SECONDS, [])

    reliability_summary: dict[str, Any] = {}
    for (group, band), diag in reliability_by_cell(primary_rows).items():
        key = f"{group.value}/{band.value}"
        if diag is None:
            reliability_summary[key] = {"underpowered": True}
        else:
            reliability_summary[key] = {
                "n_obs": diag.n_obs, "n_clusters": diag.n_clusters,
                "base_rate": diag.base_rate, "spiegelhalter_z": diag.spiegelhalter.z,
                "spiegelhalter_p": diag.spiegelhalter.p_value,
                "n_bins": diag.n_bins_effective, "holm_n_reject": diag.holm.n_reject,
            }

    decay = decay_signals(bundle["costed_by_lead"].get(PRIMARY_LEAD_SECONDS, []))
    decay_json = {
        "calendar": None if decay.calendar is None else {
            "slope": decay.calendar.slope, "slope_se": decay.calendar.slope_se,
            "p_value": decay.calendar.p_value, "projected_value": decay.calendar.projected_value,
        },
        "net_edge_by_category": decay.net_edge_by_category,
        "net_edge_by_horizon": decay.net_edge_by_horizon,
        "gross_gap_by_price_decile": decay.gross_gap_by_price_decile,
        "trade_size_mix": decay.trade_size_mix,
        "maker_taker_realized_fill": decay.maker_taker_realized_fill,
        "notes": list(decay.notes),
    }

    return {
        "overall": verdict.overall,
        "kill_reasons": list(verdict.kill_reasons),
        "headline": _cell_json(verdict.headline),
        "cells": [_cell_json(c) for c in verdict.cells],
        "n_cells_killed": verdict.n_cells_killed,
        "n_cells_survived": verdict.n_cells_survived,
        "caveats": list(verdict.caveats),
        "reliability_summary": reliability_summary,
        "decay_signals": decay_json,
        "audit": {
            "gate_labeled": len(population.labeled),
            "gate_traded": len(population.traded),
            "window_dropped": population.n_window_dropped,
            "validation_window_seen": population.n_validation_window_seen,
            "survivorship": {
                "void": population.audit.void, "scalar": population.audit.scalar,
                "never_traded": population.audit.never_traded,
            },
            "enrichment_match_rate": enr_audit.match_rate,
            "enrichment_unmatched": enr_audit.n_unmatched,
            "candle_coverage": {
                "n_attached": coverage.n_attached,
                "n_population_without_candles": coverage.n_population_without_candles,
                "n_error": coverage.n_error, "n_empty": coverage.n_empty,
                "n_post_close_dropped": coverage.n_post_close_dropped,
            },
            "n_panel_rows": len(rows),
        },
        "provenance": {
            "snapshot_id": snapshot_id(snapshot_jsonl),
            "snapshot_sha256": _snapshot_sha_from_manifest(snapshot_jsonl, manifest),
            "candles_fingerprint": _candles_fingerprint(bundle["store"]),
            "series_map_sha256": _file_sha(series_map_path),
            "fee_effective_date": EFFECTIVE_DATE,
            "lead_grid_seconds": [int(d.total_seconds()) for d in LEAD_GRID],
            "fill_side": bundle["fill"].value,
        },
    }
