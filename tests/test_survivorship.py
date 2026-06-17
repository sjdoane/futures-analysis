"""Survivorship audit-invariant tests (METHODOLOGY 3.3).

The buckets must partition the input with no silent drops; only finalized
YES/NO contracts with a settlement timeline reach the labeled set; the traded
subset is gated on positive volume; and the entry-time fillable filter applies
the two-sided-quote conjunct.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

from kalshi_flb.parse import parse_market
from kalshi_flb.records import Candle, Outcome, ResolvedContract
from kalshi_flb.survivorship import fillable_at, partition


def test_partition_buckets_and_invariant(market_payloads: list[dict[str, Any]]) -> None:
    contracts = [parse_market(p) for p in market_payloads]
    labeled, traded, audit = partition(contracts)

    # the sample has 5 markets: 1 active, 1 void, 3 finalized YES/NO with timeline
    assert audit.total == 5
    assert audit.not_finalized == 1   # KXACTIVE
    assert audit.void == 1            # KXVOID
    assert audit.scalar == 0
    assert audit.unknown == 0
    assert audit.missing_timeline == 0
    assert audit.labeled == 3
    assert audit.traded == 2          # PGA and KXTRADED-YES have volume > 0
    assert audit.never_traded == 1    # KXMVENEVERTRADED has null volume

    audit.check_invariant()
    assert len(labeled) == 3
    assert len(traded) == 2


def test_no_void_or_unfinalized_in_labeled(market_payloads: list[dict[str, Any]]) -> None:
    contracts = [parse_market(p) for p in market_payloads]
    labeled, _, _ = partition(contracts)
    for c in labeled:
        assert c.is_finalized
        assert c.result in (Outcome.YES, Outcome.NO)
        assert c.has_timeline


def test_traded_requires_positive_volume(market_payloads: list[dict[str, Any]]) -> None:
    contracts = [parse_market(p) for p in market_payloads]
    _, traded, _ = partition(contracts)
    for c in traded:
        assert c.volume is not None and c.volume > 0


def _finalized(
    ticker: str,
    result: Outcome,
    settlement_ts: datetime | None,
    volume: Decimal | None,
) -> ResolvedContract:
    return ResolvedContract(
        ticker=ticker,
        event_ticker="E",
        series_ticker="S",
        raw_category="Politics",
        market_type="binary",
        status="finalized",
        result=result,
        open_time=datetime(2026, 1, 1, tzinfo=UTC),
        close_time=datetime(2026, 1, 2, tzinfo=UTC),
        settlement_ts=settlement_ts,
        settlement_timer_seconds=300,
        settlement_value=None,
        volume=volume,
        open_interest=None,
    )


def test_finalized_yes_without_settlement_is_missing_timeline_not_labeled() -> None:
    c = _finalized("KX-NOSETTLE", Outcome.YES, settlement_ts=None, volume=Decimal("100"))
    labeled, traded, audit = partition([c])
    assert audit.missing_timeline == 1
    assert audit.labeled == 0
    assert len(labeled) == 0 and len(traded) == 0
    audit.check_invariant()


def test_unknown_result_goes_to_unknown_bucket() -> None:
    c = _finalized("KX-UNK", Outcome.UNKNOWN, datetime(2026, 1, 2, 3, tzinfo=UTC), Decimal("5"))
    _, _, audit = partition([c])
    assert audit.unknown == 1
    assert audit.labeled == 0
    audit.check_invariant()


def test_fillable_at_applies_two_sided_quote_conjunct() -> None:
    t_close = datetime(2026, 1, 2, tzinfo=UTC)
    entry = t_close - timedelta(hours=1)
    # one traded contract with a two-sided quote at entry, one without
    with_quote = _finalized("KX-Q", Outcome.YES, t_close + timedelta(hours=3), Decimal("100"))
    object.__setattr__(
        with_quote,
        "candles",
        (Candle(entry - timedelta(minutes=30), Decimal("0.80"), Decimal("0.82")),),
    )
    no_quote = _finalized("KX-NOQ", Outcome.NO, t_close + timedelta(hours=3), Decimal("100"))
    object.__setattr__(
        no_quote,
        "candles",
        (Candle(entry - timedelta(minutes=30), Decimal("0.80"), None),),  # one-sided
    )
    fillable, dropped = fillable_at([with_quote, no_quote], lambda _c: entry)
    assert [c.ticker for c in fillable] == ["KX-Q"]
    assert dropped == 1
