"""Tests for the FLB surface, the clustered calendar trend, and the gap bound."""

from __future__ import annotations

from datetime import UTC, datetime

import numpy as np
import pytest

from kalshi_flb.analysis.flb_surface import (
    calendar_trend,
    flb_gap_lower_bound,
    ols_cluster_trend,
    reliability_by_cell,
)
from kalshi_flb.analysis.panel import CalibrationRow
from kalshi_flb.categories import CategoryGroup
from kalshi_flb.horizons import HorizonBand


def test_ols_recovers_a_line_exactly() -> None:
    # values = 3 + 2x exactly -> slope 2, intercept 3 (OLS recovers a line).
    x = np.arange(30, dtype=np.float64)
    values = 3.0 + 2.0 * x
    clusters = [i // 5 for i in range(30)]  # 6 clusters
    slope, intercept, se, p, n, g = ols_cluster_trend(values, x, clusters)
    assert slope == pytest.approx(2.0, abs=1e-9)
    assert intercept == pytest.approx(3.0, abs=1e-9)
    assert n == 30 and g == 6


def test_ols_degenerate_se_is_not_significant() -> None:
    # A within-event-constant net edge on a perfect line (5 events) collapses the
    # residual variance, so the slope SE is numerical noise (~1e-17). The
    # scale-aware guard must report p_value = 1.0, NOT a spurious rejection (H2).
    x = []
    values = []
    clusters = []
    for e in range(5):
        for _ in range(4):                 # 4 identical rows per event
            x.append(float(e))
            values.append(0.1 - 0.05 * e)  # exact line, within-event constant
            clusters.append(e)
    slope, _, se, p, _, g = ols_cluster_trend(
        np.array(values), np.array(x), clusters
    )
    assert slope == pytest.approx(-0.05, abs=1e-9)
    assert se < 1e-9                       # degenerate / numerical
    assert p == 1.0                        # not significant, no spurious kill
    assert g == 5


def test_clustered_se_exceeds_singleton_se() -> None:
    # Inject a per-cluster constant shock so residuals are correlated WITHIN a
    # cluster; the cluster-robust SE must exceed the singleton (near-iid) SE.
    rng = np.random.default_rng(0)
    n_clusters, per = 20, 5
    x = np.arange(n_clusters * per, dtype=np.float64)
    cluster_ids = [i // per for i in range(n_clusters * per)]
    shocks = rng.normal(scale=1.0, size=n_clusters)
    values = 0.1 + 0.0 * x + np.array([shocks[c] for c in cluster_ids])
    _, _, se_clustered, _, _, _ = ols_cluster_trend(values, x, cluster_ids)
    singletons = list(range(n_clusters * per))
    _, _, se_singleton, _, _, _ = ols_cluster_trend(values, x, singletons)
    assert se_clustered > se_singleton


def test_calendar_trend_projection() -> None:
    # A known declining trend: value = 0.1 - 0.02 * years_from_origin. Project to
    # the target epoch; the projected value is intercept + slope * x_future.
    origin = int(datetime(2023, 1, 1, tzinfo=UTC).timestamp())
    project = int(datetime(2025, 1, 1, tzinfo=UTC).timestamp())  # ~2 years out
    epochs = [int(datetime(2023, 1, 1, tzinfo=UTC).timestamp()),
              int(datetime(2023, 7, 1, tzinfo=UTC).timestamp()),
              int(datetime(2024, 1, 1, tzinfo=UTC).timestamp()),
              int(datetime(2024, 7, 1, tzinfo=UTC).timestamp())]
    years = [(e - origin) / (365.25 * 86400.0) for e in epochs]
    values = [0.1 - 0.02 * yr for yr in years]
    events = ["a", "b", "c", "d"]
    trend = calendar_trend(values, epochs, events, origin_epoch=origin, project_to_epoch=project)
    assert trend.slope == pytest.approx(-0.02, abs=1e-6)
    x_future = (project - origin) / (365.25 * 86400.0)
    assert trend.projected_value == pytest.approx(0.1 - 0.02 * x_future, abs=1e-6)


def _flb_rows(n_events: int, per: int, price: float, yes_rate: float, seed: int,
              group: CategoryGroup = CategoryGroup.ECONOMICS) -> list[CalibrationRow]:
    rng = np.random.default_rng(seed)
    rows: list[CalibrationRow] = []
    base = int(datetime(2024, 1, 1, tzinfo=UTC).timestamp())
    for e in range(n_events):
        for _ in range(per):
            label = 1 if rng.uniform() < yes_rate else 0
            rows.append(CalibrationRow(
                ticker=f"M{e}", event_ticker=f"E{e}", series_ticker="KXCPI",
                group=group, band=HorizonBand.H3, lead_seconds=259200,
                price=price, label=label, settlement_epoch=base + e * 3600,
            ))
    return rows


def test_reliability_by_cell_recovers_injected_rate() -> None:
    rows = _flb_rows(60, 10, price=0.85, yes_rate=0.92, seed=1)
    cells = reliability_by_cell(rows, n_bins=10)
    diag = cells[(CategoryGroup.ECONOMICS, HorizonBand.H3)]
    assert diag is not None
    assert diag.base_rate == pytest.approx(0.92, abs=0.03)
    # Favorites realize ABOVE their 0.85 price: the Spiegelhalter z is negative.
    assert diag.spiegelhalter.z < 0


def test_flb_gap_lower_bound_positive_when_underpriced() -> None:
    # Price 0.80, realized YES 0.95: a clear positive gross gap; the one-sided
    # clustered lower bound on (YES rate - price) is positive.
    rows = _flb_rows(80, 10, price=0.80, yes_rate=0.95, seed=2)
    lb = flb_gap_lower_bound(rows, (0.75, 1.0))
    assert np.isfinite(lb)
    assert lb > 0.0


def test_flb_gap_lower_bound_nan_when_too_few_events() -> None:
    rows = _flb_rows(1, 1, price=0.90, yes_rate=1.0, seed=3)
    assert np.isnan(flb_gap_lower_bound(rows, (0.85, 1.0)))
