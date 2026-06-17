"""Integration tests for the assembled reliability diagram on injected FLB data.

A synthetic panel with a known favorite-longshot bias is built and the diagram
must (a) detect the miscalibration globally (Spiegelhalter), (b) show the FLB
direction per bin (longshots realize below price, favorites above), and (c)
preserve the structural invariants (bins partition the sample, the clustering
fallback is honest).
"""

from __future__ import annotations

import numpy as np

from kalshi_flb.calibration.binning import BinScheme
from kalshi_flb.calibration.reliability import compute_reliability


def _flb_panel(n: int, seed: int) -> tuple[list[float], list[int]]:
    # price uniform in [0.1, 0.9]; true YES prob amplified away from 0.5 so
    # favorites (p>0.5) realize ABOVE price and longshots BELOW: the classic FLB.
    rng = np.random.default_rng(seed)
    p = rng.uniform(0.1, 0.9, n)
    true_prob = np.clip(p + 0.15 * (p - 0.5), 0.0, 1.0)
    y = (rng.uniform(size=n) < true_prob).astype(int)
    return p.tolist(), y.tolist()


def test_reliability_detects_injected_flb() -> None:
    p, y = _flb_panel(8000, seed=0)
    d = compute_reliability(p, y, n_bins=10, scheme=BinScheme.EQUAL_COUNT)
    # Global: the FLB drives the Spiegelhalter statistic negative and significant
    # (favorites realize above price, longshots below, both contribute -ve).
    assert d.spiegelhalter.z < 0
    assert d.spiegelhalter.p_value < 0.01
    # Per bin: lowest price bin realizes below its mean price; highest above.
    low = d.bins[0]
    high = d.bins[-1]
    assert low.observed_freq < low.mean_p
    assert high.observed_freq > high.mean_p
    # The Holm correction still flags at least one mispriced band.
    assert d.holm.n_reject >= 1


def test_reliability_bins_partition_the_sample() -> None:
    p, y = _flb_panel(3000, seed=1)
    d = compute_reliability(p, y, n_bins=15)
    assert sum(b.n for b in d.bins) == d.n_obs == 3000
    assert len(d.holm.adjusted) == d.n_bins_effective == len(d.bins)


def test_reliability_well_calibrated_is_not_flagged() -> None:
    rng = np.random.default_rng(2)
    p = rng.uniform(0.05, 0.95, 8000)
    y = (rng.uniform(size=8000) < p).astype(int)  # perfectly calibrated
    d = compute_reliability(p.tolist(), y.tolist(), n_bins=10)
    assert d.spiegelhalter.p_value > 0.05
    assert d.holm.n_reject == 0


def test_reliability_clustered_path_flags_clustered_bins() -> None:
    p, y = _flb_panel(2000, seed=3)
    # Group rows into events of 4, so most bins hold >= 2 events.
    events = [i // 4 for i in range(len(p))]
    d = compute_reliability(p, y, events, n_bins=10)
    assert d.n_clusters == 500
    assert any(b.clustered for b in d.bins)
    # A clustered bin reports a finite design effect.
    clustered_bins = [b for b in d.bins if b.clustered]
    assert all(np.isfinite(b.design_effect) for b in clustered_bins)


def test_reliability_singleton_clusters_default() -> None:
    p, y = _flb_panel(1500, seed=4)
    d = compute_reliability(p, y, n_bins=10)  # event_id=None -> singletons
    assert d.n_clusters == 1500


def test_reliability_equal_width_cross_check_runs() -> None:
    p, y = _flb_panel(4000, seed=5)
    d = compute_reliability(p, y, n_bins=20, scheme=BinScheme.EQUAL_WIDTH)
    assert d.scheme is BinScheme.EQUAL_WIDTH
    assert d.n_bins_effective >= 1
