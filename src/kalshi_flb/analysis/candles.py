"""Parse the gate-window candle store and attach candles to contracts (Module 2b).

Consumes `data/candles/gate.jsonl` (one JSON line per market, written by
`scripts/pull_candlesticks.py`): `{ticker, ..., n_candles, candles: [...]}`, with
error rows `{ticker, error}` and empty rows `n_candles: 0`. The candle sub-schema
is confirmed from the real pull (2026-06-16):

- `end_period_ts`: epoch second of the interval CLOSE -> `Candle.ts` directly.
- `yes_bid`, `yes_ask`: OHLC objects `{open, high, low, close}`; the `close` is
  the prevailing quote at the interval close. A null/empty close is a one-sided
  book -> `None`.
- `price`: last-trade OHLC (NOT the quote; never used as the entry price).
- `volume`, `open_interest`: per-candle fp strings (the capacity inputs), kept
  on a separate `CandleStats` carrier so `price_as_of` stays volume-blind.

Attach enforces the price barrier at the data seam: a candle whose interval
closes at or before `close_time` is kept; one closing after `close_time` but at
or before `settlement_ts` is the known benign one-hour pull overshoot and is
dropped-and-counted; one closing after `settlement_ts` is a routing error and
raises.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from kalshi_flb.money import parse_dollars, parse_fp
from kalshi_flb.records import Candle, ResolvedContract

# The candle pull fetches through close_time + 3600s (one interval past close), so
# a candle whose interval closes within this margin of close_time is a benign
# overshoot to drop-and-count; one beyond it was never requested and is treated as
# a routing anomaly. Two hours gives the 3600s pull margin an interval of slack.
POST_CLOSE_MARGIN = timedelta(hours=2)

# The single documented field map (confirmed from the real pull). One constant
# block so a schema change is a one-line fix.
_TS_KEY = "end_period_ts"
_BID_OBJ = "yes_bid"
_ASK_OBJ = "yes_ask"
_CLOSE_KEY = "close"
_VOLUME_KEY = "volume"
_OI_KEY = "open_interest"


@dataclass(frozen=True)
class CandleStats:
    """Per-candle volume and open interest, keyed to the interval-close ts.

    Kept SEPARATE from `records.Candle` so the price barrier stays volume-blind:
    capacity reads these, `price_as_of` never does.
    """

    ts: datetime
    volume: Decimal | None
    open_interest: Decimal | None


def _close_of(obj: Any) -> str | None:
    """The `close` field of an OHLC object, or None when absent/one-sided."""
    if isinstance(obj, dict):
        val = obj.get(_CLOSE_KEY)
        if isinstance(val, str):
            return val
    return None


def parse_candle_row(row: dict[str, Any]) -> tuple[Candle, CandleStats]:
    """Parse one candle sub-object into (Candle, CandleStats).

    `ts` is built from `end_period_ts` (the interval CLOSE, never the start).
    `yes_bid`/`yes_ask` are the `close` of their OHLC objects (None when the
    close is null/empty, i.e. a one-sided book). Raises KeyError/ValueError on a
    missing or non-numeric `end_period_ts` (a malformed candle).
    """
    raw_ts = row[_TS_KEY]
    ts = datetime.fromtimestamp(int(raw_ts), tz=UTC)
    candle = Candle(
        ts=ts,
        yes_bid=parse_dollars(_close_of(row.get(_BID_OBJ))),
        yes_ask=parse_dollars(_close_of(row.get(_ASK_OBJ))),
    )
    stats = CandleStats(
        ts=ts,
        volume=parse_fp(row.get(_VOLUME_KEY)),
        open_interest=parse_fp(row.get(_OI_KEY)),
    )
    return candle, stats


@dataclass(frozen=True)
class CandleRecord:
    """One market's parsed candle history (sorted by ts, exact-dup ts dropped)."""

    ticker: str
    candles: tuple[Candle, ...]
    stats: tuple[CandleStats, ...]
    is_error: bool
    n_candles: int


def load_candle_store(gate_jsonl: Path) -> dict[str, CandleRecord]:
    """Parse the whole gate.jsonl into `{ticker: CandleRecord}`.

    Error rows (`{ticker, error}`) and empty rows (`n_candles: 0`) become records
    with empty candle tuples (flagged `is_error` for the former). Within a market
    the candles are sorted by ts ascending and exact-duplicate timestamps are
    dropped (defensive; `price_as_of` is order-independent regardless).
    """
    store: dict[str, CandleRecord] = {}
    with gate_jsonl.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            ticker = rec.get("ticker")
            if not ticker:
                continue
            ticker = str(ticker)
            if "error" in rec:
                store[ticker] = CandleRecord(ticker, (), (), is_error=True, n_candles=0)
                continue
            raw_candles = rec.get("candles") or []
            parsed: list[tuple[Candle, CandleStats]] = []
            for c in raw_candles:
                if not isinstance(c, dict):
                    continue
                try:
                    parsed.append(parse_candle_row(c))
                except (KeyError, ValueError, TypeError, OverflowError):
                    continue
            parsed.sort(key=lambda pair: pair[0].ts)
            seen_ts: set[datetime] = set()
            candles: list[Candle] = []
            stats: list[CandleStats] = []
            for candle, stat in parsed:
                if candle.ts in seen_ts:
                    continue
                seen_ts.add(candle.ts)
                candles.append(candle)
                stats.append(stat)
            store[ticker] = CandleRecord(
                ticker, tuple(candles), tuple(stats),
                is_error=False, n_candles=len(candles),
            )
    return store


@dataclass(frozen=True)
class CandleCoverageAudit:
    """Coverage of the candle store against the population it is attached to."""

    n_markets_in_store: int
    n_with_candles: int
    n_empty: int
    n_error: int
    n_attached: int
    n_population_without_candles: int
    n_post_close_dropped: int


class CandleRoutingError(RuntimeError):
    """A candle closes after settlement: a feed/routing bug, not a benign overshoot."""


def attach_candles(
    contracts: list[ResolvedContract], store: dict[str, CandleRecord]
) -> tuple[list[ResolvedContract], dict[str, tuple[CandleStats, ...]], CandleCoverageAudit]:
    """Attach store candles to each contract, enforcing the price barrier.

    Returns new (never mutated) `ResolvedContract` instances with `candles`
    populated, a `{ticker: stats}` side map for capacity, and the coverage audit.
    A candle with `ts <= close_time` is kept (the price barrier is close_time;
    settlement is irrelevant to fillability, since every entry decision time is
    strictly before close). One with `close_time < ts <= close_time +
    POST_CLOSE_MARGIN` is the benign pull overshoot (the pull fetches through
    close + 3600s), dropped and counted; one beyond that margin was never
    requested and raises `CandleRoutingError`. A contract absent from the store
    keeps `candles=()` (unfillable everywhere) and is counted.
    """
    n_with = sum(1 for r in store.values() if not r.is_error and r.n_candles > 0)
    n_empty = sum(1 for r in store.values() if not r.is_error and r.n_candles == 0)
    n_error = sum(1 for r in store.values() if r.is_error)

    out: list[ResolvedContract] = []
    stats_map: dict[str, tuple[CandleStats, ...]] = {}
    n_attached = 0
    n_without = 0
    n_post_close_dropped = 0

    for contract in contracts:
        rec = store.get(contract.ticker)
        if rec is None or rec.n_candles == 0:
            out.append(replace(contract, candles=()))
            n_without += 1
            continue
        if contract.close_time is None:
            raise CandleRoutingError(
                f"{contract.ticker}: cannot attach candles without close_time "
                f"(the price barrier is undefined)"
            )
        cutoff = contract.close_time + POST_CLOSE_MARGIN
        kept: list[Candle] = []
        kept_stats: list[CandleStats] = []
        for candle, stat in zip(rec.candles, rec.stats, strict=True):
            if candle.ts <= contract.close_time:
                kept.append(candle)
                kept_stats.append(stat)
            elif candle.ts <= cutoff:
                n_post_close_dropped += 1  # benign post-close pull overshoot
            else:
                raise CandleRoutingError(
                    f"{contract.ticker}: candle at {candle.ts.isoformat()} is more than "
                    f"{POST_CLOSE_MARGIN} past close {contract.close_time.isoformat()} "
                    f"(beyond the pull margin; a routing anomaly)"
                )
        out.append(replace(contract, candles=tuple(kept)))
        stats_map[contract.ticker] = tuple(kept_stats)
        if kept:
            n_attached += 1
        else:
            n_without += 1

    audit = CandleCoverageAudit(
        n_markets_in_store=len(store),
        n_with_candles=n_with,
        n_empty=n_empty,
        n_error=n_error,
        n_attached=n_attached,
        n_population_without_candles=n_without,
        n_post_close_dropped=n_post_close_dropped,
    )
    return out, stats_map, audit
