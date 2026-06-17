"""Tests for the volume-participation capacity proxy."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from kalshi_flb.analysis.candles import CandleStats
from kalshi_flb.analysis.capacity import (
    MIN_VIABLE_CONTRACTS,
    per_market_capacity,
    summarize_capacity,
)

_OPEN = datetime(2024, 6, 1, tzinfo=UTC)
_CLOSE = datetime(2024, 6, 11, tzinfo=UTC)  # 10 days


def _stats(volumes: list[str]) -> list[CandleStats]:
    return [CandleStats(ts=_OPEN, volume=Decimal(v), open_interest=None) for v in volumes]


def test_capacity_hand_value_boundary() -> None:
    # Total volume 20000 over 10 days -> ADV 2000 -> 0.10*ADV = 200 (the boundary).
    stats = _stats(["10000", "10000"])
    cap = per_market_capacity("M", stats, _OPEN, _CLOSE)
    assert cap.adv == 2000.0
    assert cap.volume_cap == 200.0
    assert cap.ceiling == 200.0
    assert cap.below_min_viable is False          # 200 is NOT below 200
    assert cap.depth_deferred and cap.position_limit_deferred


def test_capacity_below_min_viable_fires() -> None:
    # Total 10000 over 10 days -> ADV 1000 -> cap 100 < 200 -> robust kill signal.
    cap = per_market_capacity("M", _stats(["10000"]), _OPEN, _CLOSE)
    assert cap.ceiling == 100.0
    assert cap.below_min_viable is True


def test_capacity_min_one_day_floor() -> None:
    # A same-day market: days floored at 1, so ADV == total volume.
    cap = per_market_capacity("M", _stats(["500"]), _OPEN, _OPEN)
    assert cap.adv == 500.0
    assert cap.volume_cap == 50.0


def test_capacity_no_stats() -> None:
    cap = per_market_capacity("M", [], _OPEN, _CLOSE)
    assert cap.adv == 0.0 and cap.ceiling == 0.0
    assert cap.below_min_viable is True


def test_summarize_capacity() -> None:
    caps = [
        per_market_capacity("A", _stats(["10000"]), _OPEN, _CLOSE),   # cap 100 (below)
        per_market_capacity("B", _stats(["40000"]), _OPEN, _CLOSE),   # cap 400 (above)
        per_market_capacity("C", _stats(["20000"]), _OPEN, _CLOSE),   # cap 200 (not below)
    ]
    summ = summarize_capacity(caps)
    assert summ.n_markets == 3
    assert summ.n_below_min_viable == 1
    assert summ.frac_below_min_viable == 1 / 3
    assert summ.median_ceiling == 200.0
    assert MIN_VIABLE_CONTRACTS == 200
