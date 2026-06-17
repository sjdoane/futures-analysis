"""Lookahead-barrier guard tests (METHODOLOGY 3.1).

The outcome barrier: the label is unreachable before settlement. The price
barrier: `price_as_of(t)` never returns a quote timestamped after t.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from kalshi_flb.records import (
    Candle,
    Outcome,
    OutcomeNotAvailableError,
    ResolvedContract,
)

T_CLOSE = datetime(2026, 3, 31, 20, 0, tzinfo=UTC)
T_SETTLE = datetime(2026, 3, 31, 23, 0, tzinfo=UTC)


def make_contract(
    result: Outcome = Outcome.YES,
    settlement_ts: datetime | None = T_SETTLE,
    candles: tuple[Candle, ...] = (),
) -> ResolvedContract:
    return ResolvedContract(
        ticker="KX-TEST",
        event_ticker="KX",
        series_ticker="KX",
        raw_category="Politics",
        market_type="binary",
        status="finalized",
        result=result,
        open_time=datetime(2026, 3, 1, tzinfo=UTC),
        close_time=T_CLOSE,
        settlement_ts=settlement_ts,
        settlement_timer_seconds=300,
        settlement_value=Decimal("1.0000"),
        volume=Decimal("1000"),
        open_interest=Decimal("400"),
        candles=candles,
    )


def test_outcome_hidden_before_settlement() -> None:
    c = make_contract()
    with pytest.raises(OutcomeNotAvailableError):
        c.outcome_at(T_SETTLE - timedelta(seconds=1))
    # also hidden at the close time, which is before settlement
    with pytest.raises(OutcomeNotAvailableError):
        c.outcome_at(T_CLOSE)


def test_outcome_visible_at_and_after_settlement() -> None:
    c = make_contract(result=Outcome.YES)
    assert c.outcome_at(T_SETTLE) is Outcome.YES
    assert c.outcome_at(T_SETTLE + timedelta(hours=1)) is Outcome.YES


def test_label_at_maps_yes_no() -> None:
    assert make_contract(Outcome.YES).label_at(T_SETTLE) == 1
    assert make_contract(Outcome.NO).label_at(T_SETTLE) == 0


def test_missing_settlement_is_never_knowable() -> None:
    c = make_contract(settlement_ts=None)
    with pytest.raises(OutcomeNotAvailableError):
        c.outcome_at(datetime(2030, 1, 1, tzinfo=UTC))


def test_void_and_scalar_are_not_labels() -> None:
    with pytest.raises(ValueError):
        make_contract(Outcome.VOID).label_at(T_SETTLE)


def test_price_as_of_never_uses_a_future_quote() -> None:
    t1 = datetime(2026, 3, 1, tzinfo=UTC)
    t2 = datetime(2026, 3, 10, tzinfo=UTC)
    t3 = datetime(2026, 3, 20, tzinfo=UTC)
    candles = (
        Candle(t1, Decimal("0.40"), Decimal("0.42")),  # mid 0.41
        Candle(t2, Decimal("0.60"), Decimal("0.62")),  # mid 0.61
        Candle(t3, Decimal("0.80"), Decimal("0.82")),  # mid 0.81
    )
    c = make_contract(candles=candles)
    # before any candle: no price available
    assert c.price_as_of(t1 - timedelta(days=1)) is None
    # between t2 and t3: uses t2, NOT the future t3
    assert c.price_as_of(t2 + timedelta(days=1)) == Decimal("0.61")
    # exactly at t2: uses t2
    assert c.price_as_of(t2) == Decimal("0.61")
    # at/after the last candle: uses t3
    assert c.price_as_of(t3 + timedelta(days=1)) == Decimal("0.81")


def test_price_as_of_skips_one_sided_books() -> None:
    t1 = datetime(2026, 3, 1, tzinfo=UTC)
    t2 = datetime(2026, 3, 10, tzinfo=UTC)
    candles = (
        Candle(t1, Decimal("0.40"), Decimal("0.42")),  # two-sided, mid 0.41
        Candle(t2, Decimal("0.60"), None),             # one-sided, no mid
    )
    c = make_contract(candles=candles)
    # at t2 the book is one-sided, so the last two-sided quote (t1) is used
    assert c.price_as_of(t2 + timedelta(days=1)) == Decimal("0.41")


def test_price_as_of_is_order_independent() -> None:
    """An unsorted candle batch must not silently yield a stale price."""
    t1 = datetime(2026, 3, 1, tzinfo=UTC)
    t2 = datetime(2026, 3, 10, tzinfo=UTC)
    t3 = datetime(2026, 3, 20, tzinfo=UTC)
    # deliberately out of order (e.g. a naive stitch of historical + live)
    candles = (
        Candle(t3, Decimal("0.80"), Decimal("0.82")),  # mid 0.81
        Candle(t1, Decimal("0.40"), Decimal("0.42")),  # mid 0.41
        Candle(t2, Decimal("0.60"), Decimal("0.62")),  # mid 0.61
    )
    c = make_contract(candles=candles)
    # at t2+1d the correct at-or-before quote is t2 (0.61), not None or a stale one
    assert c.price_as_of(t2 + timedelta(days=1)) == Decimal("0.61")
    assert c.price_as_of(t3 + timedelta(days=1)) == Decimal("0.81")


def test_barrier_rejects_naive_reference_time() -> None:
    """The lookahead boundary requires tz-aware inputs (no silent mis-zoning)."""
    c = make_contract()
    naive = datetime(2026, 4, 1, 0, 0)  # no tzinfo
    with pytest.raises(ValueError):
        c.outcome_at(naive)
    with pytest.raises(ValueError):
        c.price_as_of(naive)
