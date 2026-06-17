"""Tests for the three kill-gate criteria, each isolated, plus the verdicts."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

import numpy as np

from kalshi_flb.analysis.capacity import CapacityCap
from kalshi_flb.analysis.cost import CostedRow
from kalshi_flb.analysis.kill_gate import evaluate_cell, evaluate_gate
from kalshi_flb.analysis.panel import CalibrationRow
from kalshi_flb.categories import CategoryGroup
from kalshi_flb.horizons import HorizonBand

_BASE = int(datetime(2023, 6, 1, tzinfo=UTC).timestamp())
_LEAD = 259200  # 3 days (H3)
_YEAR = int(365.25 * 86400)


def _costed(
    price: float, net: float, ticker: str, event: str, epoch: int,
    group: CategoryGroup = CategoryGroup.ECONOMICS,
) -> CostedRow:
    row = CalibrationRow(
        ticker=ticker, event_ticker=event, series_ticker="KXCPI",
        group=group, band=HorizonBand.H3, lead_seconds=_LEAD,
        price=price, label=1, settlement_epoch=epoch,
    )
    return CostedRow(
        row=row, fill_price=Decimal(str(price)), fee=Decimal("0.00"),
        net_return_per_dollar=Decimal(str(net)),
    )


def _caps(tickers: list[str], ceiling: float) -> dict[str, CapacityCap]:
    return {
        t: CapacityCap(t, adv=ceiling * 10, volume_cap=ceiling, ceiling=ceiling,
                       depth_deferred=True, position_limit_deferred=True)
        for t in tickers
    }


def test_criterion1_kills_on_inside_noise_edge() -> None:
    # 20 events x 5 rows; per event 4 YES-like (+0.16) + 1 NO (-1) -> mean -0.072,
    # one-sided lower bound < 0 -> criterion 1 fires; epochs constant (c2 N/A),
    # capacity huge (c3 does not fire).
    rows: list[CostedRow] = []
    for e in range(20):
        for j in range(5):
            net = 0.16 if j < 4 else -1.0
            rows.append(_costed(0.86, net, f"M{e}_{j}", f"E{e}", _BASE))
    caps = _caps([r.row.ticker for r in rows], ceiling=10000)
    cell = evaluate_cell(rows, caps, group=None, band=HorizonBand.H3,
                         lead_seconds=_LEAD, threshold=0.85, n_bootstrap=500)
    assert cell.criterion1 is not None and cell.criterion1.kill is True
    assert cell.criterion1.lower_bound_robust <= 0.0
    assert cell.criterion2 is None            # constant epochs -> no trend
    assert cell.criterion3 is not None and cell.criterion3.kill is False
    assert cell.kill is True


def test_criterion3_kills_on_thin_capacity() -> None:
    # Clearly positive net (c1 no), constant epochs (c2 N/A), median ceiling 100 < 200.
    rows = [_costed(0.86, 0.20, f"M{e}_{j}", f"E{e}", _BASE) for e in range(20) for j in range(5)]
    caps = _caps([r.row.ticker for r in rows], ceiling=100)
    cell = evaluate_cell(rows, caps, group=None, band=HorizonBand.H3,
                         lead_seconds=_LEAD, threshold=0.85, n_bootstrap=500)
    assert cell.criterion1 is not None and cell.criterion1.kill is False
    assert cell.criterion3 is not None and cell.criterion3.kill is True
    assert cell.kill is True


def test_criterion2_kills_on_declining_edge() -> None:
    # net = 0.1 - 0.05*years + small noise across 2023-2024; positive mean (c1 no)
    # but a significant negative trend projecting below zero -> c2 fires.
    rng = np.random.default_rng(0)
    rows: list[CostedRow] = []
    for e in range(40):
        years = (e / 39) * 2.0  # 0 .. 2 years
        epoch = _BASE + int(years * _YEAR)
        net_base = 0.1 - 0.05 * years
        for j in range(5):
            net = net_base + float(rng.normal(scale=0.005))
            rows.append(_costed(0.86, net, f"M{e}_{j}", f"E{e}", epoch))
    caps = _caps([r.row.ticker for r in rows], ceiling=10000)
    cell = evaluate_cell(rows, caps, group=None, band=HorizonBand.H3,
                         lead_seconds=_LEAD, threshold=0.85, n_bootstrap=500)
    assert cell.criterion2 is not None
    assert cell.criterion2.slope_negative and cell.criterion2.significant
    assert cell.criterion2.projects_nonpositive_2yr and cell.criterion2.kill
    assert cell.criterion1 is not None and cell.criterion1.kill is False  # mean still positive
    assert cell.kill is True


def test_clean_edge_survives() -> None:
    # Strongly positive net, flat trend, deep capacity -> no criterion fires.
    rng = np.random.default_rng(1)
    rows: list[CostedRow] = []
    for e in range(40):
        epoch = _BASE + int((e / 39) * 2.0 * _YEAR)
        for j in range(5):
            net = 0.20 + float(rng.normal(scale=0.005))
            rows.append(_costed(0.86, net, f"M{e}_{j}", f"E{e}", epoch))
    caps = _caps([r.row.ticker for r in rows], ceiling=10000)
    cell = evaluate_cell(rows, caps, group=None, band=HorizonBand.H3,
                         lead_seconds=_LEAD, threshold=0.85, n_bootstrap=500)
    assert cell.criterion1 is not None and cell.criterion1.kill is False
    assert cell.criterion2 is not None and cell.criterion2.kill is False
    assert cell.criterion3 is not None and cell.criterion3.kill is False
    assert cell.kill is False and cell.survives is True


def test_underpowered_is_inconclusive_not_kill() -> None:
    rows = [_costed(0.86, 0.0, "M1", "E1", _BASE), _costed(0.86, 0.0, "M2", "E1", _BASE)]
    caps = _caps(["M1", "M2"], ceiling=10)
    cell = evaluate_cell(rows, caps, group=None, band=HorizonBand.H3,
                         lead_seconds=_LEAD, threshold=0.85, n_bootstrap=200)
    assert cell.underpowered is True
    assert cell.kill is False
    assert cell.criterion1 is None


def test_evaluate_gate_overall_kill() -> None:
    rows = [_costed(0.86, -0.05, f"M{e}_{j}", f"E{e}", _BASE) for e in range(20) for j in range(5)]
    caps = _caps([r.row.ticker for r in rows], ceiling=10000)
    verdict = evaluate_gate({_LEAD: rows}, caps, n_bootstrap=400)
    assert verdict.overall == "KILL"
    assert verdict.headline.kill is True
    assert verdict.kill_reasons  # at least one reason recorded


def test_favorite_band_is_inclusive_of_threshold() -> None:
    # PRE_REG "at or above": a favorite at exactly 0.85 is IN the 0.85 band (L2).
    rows = [_costed(0.85, 0.10, f"M{e}_{j}", f"E{e}", _BASE) for e in range(20) for j in range(5)]
    caps = _caps([r.row.ticker for r in rows], ceiling=10000)
    cell = evaluate_cell(rows, caps, group=None, band=HorizonBand.H3,
                         lead_seconds=_LEAD, threshold=0.85, n_bootstrap=200)
    assert cell.n_favorite_obs == 100          # all 100 at exactly 0.85 included
    assert cell.underpowered is False


def test_criterion2_inconclusive_with_two_clusters() -> None:
    # A 2-event declining cell: fewer than MIN_TREND_CLUSTERS=3 -> c2 None (H2),
    # never a spurious kill from a degenerate slope SE.
    rows: list[CostedRow] = []
    for e in range(2):
        for j in range(20):
            net = 0.1 - 0.05 * e + 0.001 * j   # within-event drift, only 2 events
            epoch = _BASE + e * _YEAR
            rows.append(_costed(0.86, net, f"M{e}_{j}", f"E{e}", epoch))
    caps = _caps([r.row.ticker for r in rows], ceiling=10000)
    cell = evaluate_cell(rows, caps, group=None, band=HorizonBand.H3,
                         lead_seconds=_LEAD, threshold=0.85, n_bootstrap=200)
    assert cell.criterion2 is None              # too few clusters for a trend


def test_material_fraction_kills_when_headline_survives() -> None:
    # Pooled headline survives (one big positive category dominates), but a
    # material fraction of powered per-category cells kill -> overall KILL (M2).
    rows: list[CostedRow] = []
    # Category A: large and positive (survives, dominates the pool).
    for e in range(30):
        for j in range(5):
            rows.append(_costed(0.86, 0.20, f"A{e}_{j}", f"A{e}", _BASE, CategoryGroup.SPORTS))
    # Categories B, C, D: each inside-noise negative (each kills criterion 1).
    for grp in [CategoryGroup.POLITICS, CategoryGroup.WEATHER, CategoryGroup.CRYPTO]:
        for e in range(10):
            for j in range(5):
                g = grp.value
                rows.append(_costed(0.86, -0.05, f"{g}{e}_{j}", f"{g}{e}", _BASE, grp))
    caps = _caps([r.row.ticker for r in rows], ceiling=10000)
    verdict = evaluate_gate({_LEAD: rows}, caps, n_bootstrap=300)
    assert verdict.headline.kill is False        # the pool survives
    assert verdict.overall == "KILL"             # but 3 of 4 category cells kill
    assert any("material fraction" in r for r in verdict.kill_reasons)


def test_cells_do_not_double_count_primary_lead() -> None:
    rows = [_costed(0.86, 0.20, f"M{e}_{j}", f"E{e}", _BASE) for e in range(20) for j in range(5)]
    caps = _caps([r.row.ticker for r in rows], ceiling=10000)
    verdict = evaluate_gate({_LEAD: rows}, caps, n_bootstrap=200)
    # No counted cell is the pooled primary-lead cell (that IS the headline) (L4).
    assert not any(c.group is None and c.lead_seconds == _LEAD for c in verdict.cells)
