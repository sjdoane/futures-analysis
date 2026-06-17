"""Tests for the reliability-diagram binning primitives."""

from __future__ import annotations

import numpy as np
import pytest

from kalshi_flb.calibration.binning import (
    BinScheme,
    assign_bins,
    bin_edges,
    summarize_bins,
)


def test_equal_width_edges() -> None:
    edges = bin_edges([0.1, 0.5, 0.9], 4, BinScheme.EQUAL_WIDTH)
    assert edges == pytest.approx([0.0, 0.25, 0.5, 0.75, 1.0])


def test_equal_count_edges_split_at_quantiles() -> None:
    p = list(np.linspace(0.0, 1.0, 101))  # uniform 0..1
    edges = bin_edges(p, 4, BinScheme.EQUAL_COUNT)
    # Outer edges pinned to [0,1]; interior near the 0.25/0.5/0.75 quantiles.
    assert edges[0] == 0.0
    assert edges[-1] == 1.0
    assert edges[1] == pytest.approx(0.25, abs=0.02)
    assert edges[2] == pytest.approx(0.50, abs=0.02)


def test_equal_count_dedupes_tied_edges() -> None:
    # Heavily tied prices: many quantiles collapse, so the effective bin count
    # falls below the requested 10 rather than producing zero-width bins.
    p = [0.05] * 50 + [0.95] * 50
    edges = bin_edges(p, 10, BinScheme.EQUAL_COUNT)
    assert np.all(np.diff(edges) > 0)  # strictly increasing, no zero-width bin


def test_assign_bins_endpoints() -> None:
    edges = np.array([0.0, 0.5, 1.0])
    idx = assign_bins([0.0, 0.25, 0.5, 0.75, 1.0], edges)
    # 0.0 -> bin 0 ; 0.5 -> bin 1 (left-closed) ; 1.0 -> last bin (right-closed).
    assert idx.tolist() == [0, 0, 1, 1, 1]


def test_summarize_bins_counts_and_underpowered_flag() -> None:
    # bin 0 holds 3 obs (2 YES, 1 NO) -> underpowered (< 30 each tail).
    edges = np.array([0.0, 0.5, 1.0])
    p = [0.1, 0.2, 0.3, 0.6, 0.7, 0.8]
    y = [1, 1, 0, 1, 0, 1]
    out = summarize_bins(p, y, edges)
    assert len(out) == 2
    b0 = out[0]
    assert b0.n == 3 and b0.n_yes == 2
    assert b0.observed_freq == pytest.approx(2 / 3)
    assert b0.mean_p == pytest.approx(0.2)
    assert b0.underpowered is True


def test_summarize_bins_powered_when_both_tails_large() -> None:
    rng = np.random.default_rng(0)
    p = rng.uniform(0.4, 0.6, 200)
    y = (rng.uniform(size=200) < 0.5).astype(int)
    edges = np.array([0.0, 1.0])
    out = summarize_bins(p, y, edges, min_yes_per_bin=30)
    assert out[0].underpowered is False


def test_assign_bins_rejects_out_of_range_prices() -> None:
    # A malformed feed (negative or > max edge) must raise, not be clamped.
    edges = np.array([0.0, 0.5, 1.0])
    with pytest.raises(ValueError):
        assign_bins([-0.01, 0.3], edges)
    with pytest.raises(ValueError):
        assign_bins([0.3, 1.5], edges)


def test_bin_edges_validation() -> None:
    with pytest.raises(ValueError):
        bin_edges([], 5)
    with pytest.raises(ValueError):
        bin_edges([0.5], 0)
