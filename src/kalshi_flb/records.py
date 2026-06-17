"""Typed resolved-contract record with the structural lookahead barriers.

This is the data-layer enforcement of METHODOLOGY section 3.1. Two barriers:

1. The OUTCOME barrier: the resolved outcome is reachable only through
   `outcome_at(reference_time)`, which raises unless `reference_time` is at
   or after `settlement_ts`. A decision made before settlement cannot read
   the label.

2. The PRICE barrier: a price is reachable only through `price_as_of(t)`,
   which returns the prevailing mid quote from the candlestick history at or
   before t, and never a quote timestamped after t. The market object's
   terminal `yes_bid`/`yes_ask`/`last_price` are post-close values and are
   deliberately NOT exposed as a tradeable price; the entry price must come
   from the as-of candlestick history (verified against the live API, see
   the microstructure note).

Both barriers are guarded by tests in tests/test_records_barrier.py.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import Enum


class Outcome(Enum):
    YES = "yes"
    NO = "no"
    VOID = "void"
    SCALAR = "scalar"
    # A finalized result value not in the known set above. Kalshi's result
    # vocabulary has drifted historically; an unrecognized value is mapped
    # here so a single anomalous row does not crash a bulk pull. UNKNOWN is
    # never a 0/1 label and is dropped by the survivorship filter.
    UNKNOWN = "unknown"


class OutcomeNotAvailableError(RuntimeError):
    """Raised when the outcome is requested before its settlement time."""


def _require_aware(dt: datetime, name: str) -> None:
    """Reject a naive datetime at the lookahead boundary.

    Stored timestamps are tz-aware UTC. A naive reference time would make the
    boundary comparisons raise TypeError incidentally; rejecting it explicitly
    keeps the no-peek boundary from being bypassed by a mis-zoned caller.
    """
    if dt.tzinfo is None:
        raise ValueError(f"{name} must be timezone-aware (UTC); got a naive datetime")


@dataclass(frozen=True)
class Candle:
    """A single candlestick: a timestamp and the prevailing two-sided quote.

    `ts` MUST be the candle interval's CLOSE (end) timestamp, the instant
    through which `yes_bid` / `yes_ask` are valid. This is load-bearing for
    the price barrier: `price_as_of(t)` treats `ts <= t` as "this quote was
    fully formed at or before t", so a loader that keyed `ts` to the interval
    START would admit up to one period of future book state. The loader must
    set `ts` from the candle's end-of-period timestamp, never its start. See
    PRE_REGISTRATION.md section 2.

    `yes_bid` / `yes_ask` are mid-of-book quotes in dollars as of `ts`. Either
    may be None when the book was one-sided at that time.
    """

    ts: datetime
    yes_bid: Decimal | None
    yes_ask: Decimal | None

    def two_sided_mid(self) -> Decimal | None:
        """The mid of a two-sided quote, or None if there is no real two-sided market.

        Returns None when either side is absent (a one-sided book) OR when the mid
        is non-positive (a degenerate bid=ask=0 quote), so a 0/0 "quote" is treated
        as unfillable rather than a tradeable price of zero. A genuine extreme quote
        such as bid 0.00 / ask 0.01 has a positive mid (0.005) and is kept.
        """
        if self.yes_bid is None or self.yes_ask is None:
            return None
        mid = (self.yes_bid + self.yes_ask) / Decimal(2)
        return mid if mid > 0 else None


@dataclass(frozen=True)
class ResolvedContract:
    """A finalized Kalshi binary contract with lookahead-safe accessors.

    Timestamps are timezone-aware UTC. `candles` is the price history backing
    `price_as_of`; each `Candle.ts` is the interval close (see `Candle`). The
    accessor does not assume the candles are sorted. The terminal book fields
    from the market object are intentionally absent here: they are post-close
    and must not be used as an entry price.
    """

    ticker: str
    event_ticker: str
    series_ticker: str | None
    raw_category: str | None
    market_type: str
    status: str
    result: Outcome
    open_time: datetime | None
    close_time: datetime | None
    settlement_ts: datetime | None
    settlement_timer_seconds: int | None
    settlement_value: Decimal | None
    volume: Decimal | None
    open_interest: Decimal | None
    candles: tuple[Candle, ...] = ()

    @property
    def is_finalized(self) -> bool:
        return self.status == "finalized"

    @property
    def is_labeled(self) -> bool:
        """A usable 0/1 outcome: finalized and resolved YES or NO."""
        return self.is_finalized and self.result in (Outcome.YES, Outcome.NO)

    @property
    def has_timeline(self) -> bool:
        """Whether the contract has the timestamps needed to be placed safely."""
        return self.close_time is not None and self.settlement_ts is not None

    def outcome_at(self, reference_time: datetime) -> Outcome:
        """Return the outcome, but only if it was known at `reference_time`.

        Enforces the no-lookahead label barrier: a `reference_time` before
        `settlement_ts` cannot see the result. Use `settlement_ts` (not the
        earlier `determined` time) as the conservative no-peek boundary. A
        contract with no recorded `settlement_ts` is treated as never
        knowable (the conservative choice), so the outcome is unavailable.

        Raises:
          OutcomeNotAvailableError: when there is no `settlement_ts`, or when
            `reference_time < settlement_ts`.
        """
        _require_aware(reference_time, "reference_time")
        if self.settlement_ts is None:
            raise OutcomeNotAvailableError(
                f"{self.ticker}: no settlement_ts recorded; outcome is not knowable"
            )
        if reference_time < self.settlement_ts:
            raise OutcomeNotAvailableError(
                f"{self.ticker}: outcome requested at {reference_time.isoformat()} "
                f"but not settled until {self.settlement_ts.isoformat()}"
            )
        return self.result

    def label_at(self, reference_time: datetime) -> int:
        """The 0/1 YES label, gated by `outcome_at`.

        Raises OutcomeNotAvailableError before settlement, and ValueError if
        the contract is not a clean YES/NO (void or scalar).
        """
        outcome = self.outcome_at(reference_time)
        if outcome is Outcome.YES:
            return 1
        if outcome is Outcome.NO:
            return 0
        raise ValueError(f"{self.ticker}: outcome {outcome.value} is not a 0/1 label")

    def price_as_of(self, t: datetime) -> Decimal | None:
        """The prevailing two-sided mid quote at or before t, else None.

        Returns the two-sided mid of the candle with the largest `ts <= t`.
        Never uses a candle timestamped after t (the no-lookahead price
        barrier; `Candle.ts` is the interval close, see `Candle`). Returns
        None when no two-sided quote existed at or before t, meaning the
        contract was not fillable at that time. The scan is order-independent
        (it does not assume the candles are pre-sorted), so a stitched or
        out-of-order batch cannot silently yield a stale price.
        """
        _require_aware(t, "t")
        best: Decimal | None = None
        best_ts: datetime | None = None
        for candle in self.candles:
            if candle.ts > t:
                continue
            mid = candle.two_sided_mid()
            if mid is None:
                continue
            if best_ts is None or candle.ts >= best_ts:
                best_ts = candle.ts
                best = mid
        return best
