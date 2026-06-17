"""Historical-vs-live routing tests (METHODOLOGY 3.3).

A settled-time window straddling the cutoff must split into a historical
segment (strictly before the cutoff) and a live segment (at or after it),
with no gap and no overlap.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from kalshi_flb.client import candlesticks_path, cutoff_date_to_ts, plan_settled_routing

CUTOFF = 1000


def test_window_entirely_before_cutoff_is_historical() -> None:
    segs = plan_settled_routing(CUTOFF, 200, 800)
    assert len(segs) == 1
    assert segs[0].historical and segs[0].min_ts == 200 and segs[0].max_ts == 800


def test_window_entirely_after_cutoff_is_live() -> None:
    segs = plan_settled_routing(CUTOFF, 1100, 1500)
    assert len(segs) == 1
    assert not segs[0].historical and segs[0].min_ts == 1100 and segs[0].max_ts == 1500


def test_window_straddling_cutoff_splits_with_no_gap_or_overlap() -> None:
    segs = plan_settled_routing(CUTOFF, 500, 1500)
    assert len(segs) == 2
    hist, live = segs
    assert hist.historical and hist.min_ts == 500 and hist.max_ts == 999
    assert (not live.historical) and live.min_ts == 1000 and live.max_ts == 1500
    # contiguous, no overlap
    assert hist.max_ts + 1 == live.min_ts


def test_min_equal_to_cutoff_is_all_live() -> None:
    segs = plan_settled_routing(CUTOFF, 1000, 1500)
    assert len(segs) == 1
    assert not segs[0].historical


def test_inverted_window_raises() -> None:
    with pytest.raises(ValueError):
        plan_settled_routing(CUTOFF, 1500, 500)


def test_candlesticks_path_routes_live_vs_historical() -> None:
    # live nests under the series; historical drops the series segment
    assert candlesticks_path("KXS", "KXS-1", historical=False) == (
        "/series/KXS/markets/KXS-1/candlesticks"
    )
    assert candlesticks_path("KXS", "KXS-1", historical=True) == (
        "/historical/markets/KXS-1/candlesticks"
    )


def test_cutoff_date_to_ts_is_midnight_utc_epoch_second() -> None:
    ts = cutoff_date_to_ts("2026-04-16T00:00:00Z")
    expected = int(datetime(2026, 4, 16, tzinfo=UTC).timestamp())
    assert ts == expected
    # the day before the cutoff routes historical, the cutoff day routes live
    segs = plan_settled_routing(ts, ts - 86400, ts + 86400)
    assert len(segs) == 2
    assert segs[0].historical and segs[0].max_ts == ts - 1
    assert (not segs[1].historical) and segs[1].min_ts == ts
