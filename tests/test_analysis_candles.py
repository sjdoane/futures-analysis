"""Tests for the candle store parser and the attach price barrier."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from kalshi_flb.analysis.candles import (
    CandleRoutingError,
    attach_candles,
    load_candle_store,
    parse_candle_row,
)
from kalshi_flb.records import Outcome, ResolvedContract

_CLOSE = datetime(2024, 6, 14, 12, 0, tzinfo=UTC)
_SETTLE = datetime(2024, 6, 15, 12, 0, tzinfo=UTC)


def _candle(ts: datetime, bid: str | None, ask: str | None, vol: str = "960.00") -> dict:
    def ohlc(close: str | None) -> dict:
        return {"open": "0.40", "high": "0.50", "low": "0.28", "close": close}

    return {
        "end_period_ts": int(ts.timestamp()),
        "yes_bid": ohlc(bid),
        "yes_ask": ohlc(ask),
        "price": {"close": "0.48", "mean": "0.42"},
        "volume": vol,
        "open_interest": "100.00",
    }


def _contract(ticker: str) -> ResolvedContract:
    return ResolvedContract(
        ticker=ticker, event_ticker="E-1", series_ticker=None, raw_category=None,
        market_type="binary", status="finalized", result=Outcome.YES,
        open_time=datetime(2024, 6, 1, tzinfo=UTC), close_time=_CLOSE, settlement_ts=_SETTLE,
        settlement_timer_seconds=None, settlement_value=None, volume=Decimal("100"),
        open_interest=None,
    )


def test_parse_candle_row_uses_close_and_interval_end() -> None:
    ts = datetime(2024, 6, 14, 10, 0, tzinfo=UTC)
    candle, stats = parse_candle_row(_candle(ts, "0.46", "0.54"))
    assert candle.ts == ts                          # end_period_ts -> interval CLOSE
    assert candle.yes_bid == Decimal("0.46")        # the close of the bid OHLC
    assert candle.yes_ask == Decimal("0.54")
    assert candle.two_sided_mid() == Decimal("0.50")
    assert stats.volume == Decimal("960.00")
    assert stats.open_interest == Decimal("100.00")


def test_parse_candle_row_one_sided() -> None:
    ts = datetime(2024, 6, 14, 10, 0, tzinfo=UTC)
    candle, _ = parse_candle_row(_candle(ts, "0.46", None))  # null ask close
    assert candle.yes_bid == Decimal("0.46")
    assert candle.yes_ask is None
    assert candle.two_sided_mid() is None


def test_load_candle_store_handles_error_and_empty(tmp_path: Path) -> None:
    p = tmp_path / "gate.jsonl"
    rows = [
        {"ticker": "GOOD", "n_candles": 2, "candles": [
            _candle(datetime(2024, 6, 14, 9, tzinfo=UTC), "0.40", "0.42"),
            _candle(datetime(2024, 6, 14, 10, tzinfo=UTC), "0.46", "0.54"),
        ]},
        {"ticker": "EMPTY", "n_candles": 0, "candles": []},
        {"ticker": "ERR", "error": "boom"},
    ]
    p.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    store = load_candle_store(p)
    assert store["GOOD"].n_candles == 2 and not store["GOOD"].is_error
    # sorted by ts ascending
    assert store["GOOD"].candles[0].ts < store["GOOD"].candles[1].ts
    assert store["EMPTY"].n_candles == 0 and not store["EMPTY"].is_error
    assert store["ERR"].is_error and store["ERR"].n_candles == 0


def test_attach_keeps_pre_close_drops_overshoot(tmp_path: Path) -> None:
    p = tmp_path / "gate.jsonl"
    rows = [{"ticker": "M1", "n_candles": 2, "candles": [
        _candle(datetime(2024, 6, 14, 10, tzinfo=UTC), "0.46", "0.54"),   # before close: kept
        _candle(datetime(2024, 6, 14, 13, tzinfo=UTC), "0.00", "0.01"),   # post-close: dropped
    ]}]
    p.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    store = load_candle_store(p)
    out, stats_map, audit = attach_candles([_contract("M1")], store)
    assert len(out[0].candles) == 1                  # the overshoot candle dropped
    assert out[0].candles[0].ts == datetime(2024, 6, 14, 10, tzinfo=UTC)
    assert audit.n_post_close_dropped == 1
    assert audit.n_attached == 1
    assert len(stats_map["M1"]) == 1


def test_attach_raises_only_beyond_pull_margin(tmp_path: Path) -> None:
    # A candle a day-plus past close is beyond the pull margin -> routing anomaly.
    p = tmp_path / "gate.jsonl"
    rows = [{"ticker": "M1", "n_candles": 1, "candles": [
        _candle(datetime(2024, 6, 16, 0, tzinfo=UTC), "0.46", "0.54"),    # ~1.5d past close
    ]}]
    p.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    store = load_candle_store(p)
    with pytest.raises(CandleRoutingError):
        attach_candles([_contract("M1")], store)


def _tight_gap_contract() -> ResolvedContract:
    # close 12:00, settlement only 5 minutes later (a sub-hour close->settle gap).
    return ResolvedContract(
        ticker="TIGHT", event_ticker="E-1", series_ticker=None, raw_category=None,
        market_type="binary", status="finalized", result=Outcome.YES,
        open_time=datetime(2024, 6, 1, tzinfo=UTC), close_time=_CLOSE,
        settlement_ts=_CLOSE + timedelta(minutes=5),
        settlement_timer_seconds=None, settlement_value=None, volume=Decimal("100"),
        open_interest=None,
    )


def test_attach_tight_gap_drops_overshoot_not_raises(tmp_path: Path) -> None:
    # The benign +3600s pull overshoot candle lands AFTER settlement (5min gap)
    # but within the 2h margin; it must be dropped-and-counted, NOT raised (H1).
    p = tmp_path / "gate.jsonl"
    rows = [{"ticker": "TIGHT", "n_candles": 2, "candles": [
        _candle(_CLOSE - timedelta(hours=1), "0.46", "0.54"),       # pre-close: kept
        _candle(_CLOSE + timedelta(minutes=50), "0.00", "0.01"),    # post-settle, <2h: dropped
    ]}]
    p.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    store = load_candle_store(p)
    out, _stats, audit = attach_candles([_tight_gap_contract()], store)
    assert len(out[0].candles) == 1            # the overshoot dropped, not raised
    assert audit.n_post_close_dropped == 1


def test_zero_zero_candle_is_unfillable() -> None:
    # A degenerate bid=0/ask=0 candle has no real two-sided market -> mid is None,
    # so price_as_of treats it as unfillable (M1), never a price of zero.
    ts = datetime(2024, 6, 14, 10, tzinfo=UTC)
    candle, _stats = parse_candle_row(_candle(ts, "0.00", "0.00"))
    assert candle.yes_bid == Decimal("0.00") and candle.yes_ask == Decimal("0.00")
    assert candle.two_sided_mid() is None
    # but a genuine extreme bid 0.00 / ask 0.01 keeps a positive mid 0.005
    extreme, _ = parse_candle_row(_candle(ts, "0.00", "0.01"))
    assert extreme.two_sided_mid() == Decimal("0.005")


def test_attach_missing_market_counts_without_candles(tmp_path: Path) -> None:
    p = tmp_path / "gate.jsonl"
    row = {"ticker": "OTHER", "n_candles": 0, "candles": []}
    p.write_text(json.dumps(row) + "\n", encoding="utf-8")
    store = load_candle_store(p)
    out, stats_map, audit = attach_candles([_contract("ABSENT")], store)
    assert out[0].candles == ()
    assert audit.n_population_without_candles == 1
    assert "ABSENT" not in stats_map
