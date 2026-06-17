"""Parse a raw Kalshi market API payload into a typed ResolvedContract.

Field names follow the live schema verified 2026-06-15 (see the
microstructure note's "Live-API verification" section). Money fields are the
`*_dollars` decimal strings; sizes are the `*_fp` fixed-point strings; both
are parsed to Decimal. Timestamps are ISO 8601 with a trailing Z; Python
3.11 `datetime.fromisoformat` parses the Z and fractional seconds.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from .money import parse_dollars, parse_fp
from .records import Outcome, ResolvedContract


def parse_timestamp(value: str | None) -> datetime | None:
    """Parse an ISO 8601 timestamp (trailing Z) to a timezone-aware UTC datetime."""
    if value is None or value == "":
        return None
    # fromisoformat handles the trailing Z and fractional seconds in 3.11+.
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _parse_result(result_raw: Any) -> Outcome:
    """Decode the `result` field leniently.

    None or empty string (an unresolved or not-yet-settled market) maps to
    VOID, which `is_labeled` rejects. A recognized value maps to its Outcome.
    An UNRECOGNIZED non-empty value maps to UNKNOWN rather than raising, so a
    single drifted result string does not abort a bulk pull mid-stream (the
    survivorship discipline forbids silent truncation). UNKNOWN is dropped by
    the survivorship filter and never treated as a 0/1 label.
    """
    if not result_raw:
        return Outcome.VOID
    try:
        return Outcome(result_raw)
    except ValueError:
        return Outcome.UNKNOWN


def parse_market(payload: dict[str, Any]) -> ResolvedContract:
    """Build a ResolvedContract from a raw market object.

    Candles are NOT included here; the loader attaches them separately via
    the candlestick endpoint. Timestamps are parsed leniently (a dropped
    market such as a void or never-finalized contract may legitimately lack
    a settlement time). A labeled contract that is missing its close or
    settlement time fails `has_timeline` and is dropped by the survivorship
    filter rather than reaching the labeled set; the outcome barrier treats a
    missing settlement time as never-knowable. An unrecognized `result` value
    maps to `Outcome.UNKNOWN` (also dropped) instead of crashing the loader.
    A payload with no `ticker` is malformed and raises (the loader wraps
    per-row parsing so one bad row is recorded, not fatal).
    """
    ticker = str(payload["ticker"])
    result = _parse_result(payload.get("result"))

    return ResolvedContract(
        ticker=ticker,
        event_ticker=str(payload.get("event_ticker", "")),
        series_ticker=payload.get("series_ticker"),
        raw_category=payload.get("category"),
        market_type=str(payload.get("market_type", "")),
        status=str(payload.get("status", "")),
        result=result,
        open_time=parse_timestamp(payload.get("open_time")),
        close_time=parse_timestamp(payload.get("close_time")),
        settlement_ts=parse_timestamp(payload.get("settlement_ts")),
        settlement_timer_seconds=payload.get("settlement_timer_seconds"),
        settlement_value=parse_dollars(payload.get("settlement_value_dollars")),
        volume=parse_fp(payload.get("volume_fp")),
        open_interest=parse_fp(payload.get("open_interest_fp")),
    )
