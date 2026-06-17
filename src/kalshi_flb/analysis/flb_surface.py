"""The FLB surface, clustered inference, and decay signals (Module 4).

Quantifies the favorite-longshot bias as observed-YES-minus-price over price band
x category x horizon, reusing the Phase 2a calibration package (event-clustered
Wilson bars, the cluster-aware per-bin score test, Holm, and the clustered
Spiegelhalter z). The only NEW statistic here is the calendar-trend OLS with an
event-clustered standard error, which is the kill-gate criterion-2 input.

Calendar-trend specification (resolving design conflict C4): per-observation OLS
of the value (the net-of-cost edge for criterion 2; the gross gap for the
descriptive decay signal) on settlement time in years, with a cluster-robust
(sandwich) standard error clustered on `event_ticker`, so mutually-exclusive
siblings do not inflate the t-statistic. The p-value uses the cluster-t with
G-1 degrees of freedom.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

import numpy as np
import numpy.typing as npt
from scipy import stats

from kalshi_flb.analysis.cost import CostedRow
from kalshi_flb.analysis.load import GATE_WINDOW
from kalshi_flb.analysis.panel import CalibrationRow
from kalshi_flb.calibration.intervals import wilson_lower_bound_clustered
from kalshi_flb.calibration.reliability import ReliabilityDiagram, compute_reliability
from kalshi_flb.categories import CategoryGroup
from kalshi_flb.horizons import HorizonBand

SECONDS_PER_YEAR = 365.25 * 86400.0
# The calendar origin (the gate window start) and the projection target (two
# years past the sample end 2026-05-31), both frozen from PRE_REGISTRATION.
ORIGIN_EPOCH = GATE_WINDOW.min_ts
PROJECT_TO_EPOCH = int(datetime(2028, 5, 31, tzinfo=UTC).timestamp())


@dataclass(frozen=True)
class CalendarTrend:
    """An event-clustered OLS trend of a value on settlement time (years)."""

    slope: float           # per-year change
    slope_se: float        # cluster-robust standard error
    p_value: float         # two-sided cluster-t
    intercept: float
    projected_value: float  # linear projection at PROJECT_TO_EPOCH
    n_obs: int
    n_clusters: int


def ols_cluster_trend(
    values: npt.NDArray[np.float64],
    x_years: npt.NDArray[np.float64],
    cluster_ids: Sequence[object],
) -> tuple[float, float, float, float, int, int]:
    """OLS of `values` on `x_years` with an event-clustered (sandwich) SE.

    Returns (slope, intercept, slope_se, p_value, n_obs, n_clusters). The
    cluster-robust variance is `(X'X)^-1 (sum_c X_c' u_c u_c' X_c) (X'X)^-1` with
    the standard Stata finite-sample correction `(G/(G-1)) * ((n-1)/(n-k))`; the
    p-value is the two-sided cluster-t with `G-1` degrees of freedom. Requires at
    least two clusters and a non-degenerate `x_years`.
    """
    n = int(values.size)
    if n < 3:
        raise ValueError(f"need >= 3 observations for a trend; got {n}")
    if x_years.std() == 0.0:
        raise ValueError("x_years is degenerate (no calendar spread)")
    design = np.column_stack([np.ones(n), x_years])
    xtx = design.T @ design
    xtx_inv = np.linalg.inv(xtx)
    beta = xtx_inv @ (design.T @ values)
    resid = values - design @ beta

    labels = list(cluster_ids)
    unique = sorted(set(labels), key=lambda v: str(v))
    g = len(unique)
    if g < 2:
        raise ValueError(f"cluster-robust trend needs >= 2 clusters; got {g}")
    index: dict[object, list[int]] = {}
    for i, lab in enumerate(labels):
        index.setdefault(lab, []).append(i)
    meat = np.zeros((2, 2), dtype=np.float64)
    for lab in unique:
        idx = index[lab]
        xc = design[idx]
        uc = resid[idx]
        score = xc.T @ uc
        meat += np.outer(score, score)
    k = 2
    correction = (g / (g - 1.0)) * ((n - 1.0) / (n - k))
    var_beta = correction * (xtx_inv @ meat @ xtx_inv)
    slope = float(beta[1])
    intercept = float(beta[0])
    # The sandwich diagonal can go slightly negative from floating error in a
    # degenerate cell; clamp to a zero SE (which the guard below treats as
    # not-significant) rather than take sqrt of a negative.
    var_slope = float(var_beta[1, 1])
    slope_se = float(np.sqrt(var_slope)) if var_slope > 0.0 else 0.0
    # A numerically-degenerate SE (a near-perfect within-cluster fit on a line)
    # produces an astronomical t-statistic from floating-point noise, not real
    # significance. Guard scale-aware on the data magnitude, not just se == 0, so
    # a thin collinear cell cannot manufacture a spurious calendar-trend kill.
    scale = max(abs(slope), float(np.std(values)), 1e-12)
    if slope_se <= 1e-9 * scale:
        p_value = 1.0
    else:
        t_stat = slope / slope_se
        p_value = float(2.0 * stats.t.sf(abs(t_stat), g - 1))
    return slope, intercept, slope_se, p_value, n, g


def calendar_trend(
    values: Sequence[float],
    settlement_epochs: Sequence[int],
    event_ids: Sequence[object],
    *,
    origin_epoch: int = ORIGIN_EPOCH,
    project_to_epoch: int = PROJECT_TO_EPOCH,
) -> CalendarTrend:
    """Event-clustered calendar trend of `values` on settlement time in years.

    The projection is the fitted line evaluated at `project_to_epoch` (two years
    past the sample end), the criterion-2 "linear projection" quantity.
    """
    v = np.asarray(values, dtype=np.float64)
    x = (np.asarray(settlement_epochs, dtype=np.float64) - origin_epoch) / SECONDS_PER_YEAR
    slope, intercept, slope_se, p_value, n_obs, g = ols_cluster_trend(v, x, event_ids)
    x_future = (project_to_epoch - origin_epoch) / SECONDS_PER_YEAR
    projected = intercept + slope * x_future
    return CalendarTrend(
        slope=slope,
        slope_se=slope_se,
        p_value=p_value,
        intercept=intercept,
        projected_value=projected,
        n_obs=n_obs,
        n_clusters=g,
    )


def calendar_trend_of_net_edge(
    costed: Sequence[CostedRow], **kwargs: int
) -> CalendarTrend:
    """Calendar trend of the net-of-cost edge (the criterion-2 quantity)."""
    values = [float(c.net_return_per_dollar) for c in costed]
    epochs = [c.row.settlement_epoch for c in costed]
    events = [c.row.event_ticker for c in costed]
    return calendar_trend(values, epochs, events, **kwargs)


def reliability_by_cell(
    rows: Sequence[CalibrationRow], *, n_bins: int = 10
) -> dict[tuple[CategoryGroup, HorizonBand], ReliabilityDiagram | None]:
    """Compute a reliability diagram per (category, horizon) cell.

    A degenerate cell (too few rows or events, or a non-positive Spiegelhalter
    variance) maps to None rather than aborting the surface; the caller reports
    it as inconclusive.
    """
    cells: dict[tuple[CategoryGroup, HorizonBand], list[CalibrationRow]] = {}
    for r in rows:
        cells.setdefault((r.group, r.band), []).append(r)
    out: dict[tuple[CategoryGroup, HorizonBand], ReliabilityDiagram | None] = {}
    for key, cell_rows in cells.items():
        p = [r.price for r in cell_rows]
        y = [r.label for r in cell_rows]
        events = [r.event_ticker for r in cell_rows]
        try:
            out[key] = compute_reliability(p, y, events, n_bins=n_bins)
        except (ValueError, ZeroDivisionError):
            out[key] = None
    return out


def flb_gap_lower_bound(
    rows: Sequence[CalibrationRow], price_band: tuple[float, float]
) -> float:
    """One-sided 95% event-clustered Wilson lower bound on the realized YES rate
    minus the mean price, for the favorite band (the gross calibration-gap side
    view). Returns nan when the band has too few events to cluster.
    """
    lo_p, hi_p = price_band
    # "At or above" the threshold (PRE_REGISTRATION sections 5/9): inclusive lower.
    band_rows = [r for r in rows if lo_p <= r.price <= hi_p]
    if len(band_rows) < 2:
        return float("nan")
    y = [r.label for r in band_rows]
    events = [r.event_ticker for r in band_rows]
    mean_price = float(np.mean([r.price for r in band_rows]))
    try:
        lb = wilson_lower_bound_clustered(y, events, 0.95)
    except ValueError:
        return float("nan")
    return lb - mean_price


class Computability:
    COMPUTABLE = "computable"
    PARTIAL = "partial"
    NOT_COMPUTABLE = "not_computable"


@dataclass(frozen=True)
class DecaySignalReport:
    """The computable decay signals plus honest flags for the deferred ones."""

    calendar: CalendarTrend | None              # signal 1 (== criterion 2)
    net_edge_by_category: dict[str, float]      # signal 3
    net_edge_by_horizon: dict[str, float]       # signal 4
    gross_gap_by_price_decile: dict[str, float]  # signal 5 (price-extreme)
    net_edge_by_volume_tercile: dict[str, float]  # signal 2 (liquidity, partial)
    trade_size_mix: str                         # signal 6 (NOT_COMPUTABLE)
    maker_taker_realized_fill: str              # signal 7 fill half (NOT_COMPUTABLE)
    notes: tuple[str, ...]


def _mean_net(costed: Sequence[CostedRow]) -> float:
    if not costed:
        return float("nan")
    return float(np.mean([float(c.net_return_per_dollar) for c in costed]))


def decay_signals(
    costed: Sequence[CostedRow], favorite_band: tuple[float, float] = (0.85, 1.0)
) -> DecaySignalReport:
    """The five computable decay signals (calendar, category, horizon, price
    extreme, liquidity-partial) and the two deferred ones (trade-size mix,
    maker-vs-taker realized fill), flagged NOT_COMPUTABLE rather than faked.
    """
    lo_p, hi_p = favorite_band
    fav = [c for c in costed if lo_p <= c.row.price <= hi_p]

    cal: CalendarTrend | None
    try:
        cal = calendar_trend_of_net_edge(fav) if len(fav) >= 3 else None
    except ValueError:
        cal = None

    by_cat: dict[str, list[CostedRow]] = {}
    by_horizon: dict[str, list[CostedRow]] = {}
    for c in fav:
        by_cat.setdefault(c.row.group.value, []).append(c)
        by_horizon.setdefault(c.row.band.value, []).append(c)

    # Price-extreme concentration: gross gap (observed - price) per price decile
    # over ALL rows (not just the favorite band).
    prices = np.array([c.row.price for c in costed], dtype=np.float64)
    gaps = np.array([float(c.row.label) - c.row.price for c in costed], dtype=np.float64)
    by_decile: dict[str, float] = {}
    if prices.size:
        deciles = np.clip((prices * 10).astype(int), 0, 9)
        for d in range(10):
            mask = deciles == d
            if mask.any():
                by_decile[f"[{d / 10:.1f},{(d + 1) / 10:.1f})"] = float(gaps[mask].mean())

    # Liquidity (PARTIAL): net edge by volume tercile of the favorite band's ADV
    # is deferred to the capacity module's per-market volumes; here we tercile by
    # the contract-level volume already on the record is unavailable, so the
    # volume tercile is left for the orchestrator to fill from CandleStats. We
    # report the favorite-band split by the fee-routed series presence as a
    # stand-in is NOT meaningful, so this stays empty unless wired with volumes.
    by_vol_tercile: dict[str, float] = {}

    return DecaySignalReport(
        calendar=cal,
        net_edge_by_category={k: _mean_net(v) for k, v in by_cat.items()},
        net_edge_by_horizon={k: _mean_net(v) for k, v in by_horizon.items()},
        gross_gap_by_price_decile=by_decile,
        net_edge_by_volume_tercile=by_vol_tercile,
        trade_size_mix=Computability.NOT_COMPUTABLE,
        maker_taker_realized_fill=Computability.NOT_COMPUTABLE,
        notes=(
            "trade-size mix needs the per-trade endpoint (not pulled)",
            "maker-vs-taker realized fill needs order-by-order fill data (METHODOLOGY 11); "
            "the maker arithmetic is computed but the realized non-fill haircut is deferred",
            "liquidity volume terciles are computed in the orchestrator from CandleStats volumes",
        ),
    )
