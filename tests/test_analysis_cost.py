"""Tests for the net-of-cost favorite-side return arithmetic (the worked examples)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from kalshi_flb.analysis.cost import (
    attach_returns,
    entry_quote_at,
    fill_price,
    net_favorite_return_per_dollar,
)
from kalshi_flb.analysis.panel import CalibrationRow
from kalshi_flb.categories import CategoryGroup
from kalshi_flb.fees import Side, fee_for_fill
from kalshi_flb.horizons import HorizonBand
from kalshi_flb.records import Candle, Outcome, ResolvedContract


def test_worked_example_a_maker_long_tail_free() -> None:
    # Maker, mid 0.85, long-tail series (DEFAULT maker = 0): fee $0.00.
    net_yes, fee = net_favorite_return_per_dollar(Decimal("0.85"), 1, Side.MAKER, "SAGAWARDACTR")
    assert fee == Decimal("0.00")
    assert net_yes == (Decimal("1") - Decimal("0.85")) / Decimal("0.85")   # 0.15 / 0.85
    net_no, _ = net_favorite_return_per_dollar(Decimal("0.85"), 0, Side.MAKER, "SAGAWARDACTR")
    assert net_no == Decimal("-1")


def test_zero_at_calibration_identity() -> None:
    # A perfectly calibrated 0.85 favorite (YES rate 0.85) has ZERO net edge
    # when the maker fee is free; the FLB claim is the realized rate EXCEEDS 0.85.
    net_yes, _ = net_favorite_return_per_dollar(Decimal("0.85"), 1, Side.MAKER, "SAGAWARDACTR")
    net_no, _ = net_favorite_return_per_dollar(Decimal("0.85"), 0, Side.MAKER, "SAGAWARDACTR")
    mean = Decimal("0.85") * net_yes + Decimal("0.15") * net_no
    assert mean == Decimal("0")


def test_worked_example_b_taker_general() -> None:
    # Taker, ask 0.86, general series (taker 0.07): fee = ceil(0.07*0.86*0.14) = $0.01.
    net_yes, fee = net_favorite_return_per_dollar(Decimal("0.86"), 1, Side.TAKER, "SAGAWARDACTR")
    assert fee == Decimal("0.01")
    assert net_yes == (Decimal("1") - Decimal("0.86") - Decimal("0.01")) / Decimal("0.86")
    net_no, _ = net_favorite_return_per_dollar(Decimal("0.86"), 0, Side.TAKER, "SAGAWARDACTR")
    # The fee makes the loss exceed 100% of committed capital.
    assert net_no == (Decimal("0") - Decimal("0.86") - Decimal("0.01")) / Decimal("0.86")
    assert net_no < Decimal("-1")


def test_worked_example_c_maker_marquee() -> None:
    # Maker, mid 0.85, marquee maker-fee series KXCPI (maker 0.0175):
    # fee = ceil(0.0175*0.85*0.15) = ceil(0.00223) = $0.01.
    net_yes, fee = net_favorite_return_per_dollar(Decimal("0.85"), 1, Side.MAKER, "KXCPI")
    assert fee == Decimal("0.01")
    assert net_yes == (Decimal("1") - Decimal("0.85") - Decimal("0.01")) / Decimal("0.85")


def test_fee_matches_fee_for_fill_independently() -> None:
    for px, side, series in [
        (Decimal("0.85"), Side.MAKER, "SAGAWARDACTR"),
        (Decimal("0.86"), Side.TAKER, "SAGAWARDACTR"),
        (Decimal("0.85"), Side.MAKER, "KXCPI"),
        (Decimal("0.50"), Side.TAKER, "KXINXU"),   # index series, taker 0.035 by prefix
    ]:
        _, fee = net_favorite_return_per_dollar(px, 1, side, series)
        assert fee == fee_for_fill(Decimal(1), px, side, series)


def test_entry_quote_and_fill_price() -> None:
    close = datetime(2024, 6, 14, 12, tzinfo=UTC)
    t = close - timedelta(days=3)
    candle = Candle(ts=t - timedelta(hours=1), yes_bid=Decimal("0.84"), yes_ask=Decimal("0.86"))
    contract = ResolvedContract(
        ticker="M", event_ticker="E-1", series_ticker=None, raw_category=None,
        market_type="binary", status="finalized", result=Outcome.YES,
        open_time=datetime(2024, 6, 1, tzinfo=UTC), close_time=close,
        settlement_ts=datetime(2024, 6, 15, tzinfo=UTC), settlement_timer_seconds=None,
        settlement_value=None, volume=Decimal("100"), open_interest=None, candles=(candle,),
    )
    quote = entry_quote_at(contract, t)
    assert quote is not None
    assert quote.mid == Decimal("0.85")
    assert quote.half_spread == Decimal("0.01")
    assert fill_price(quote, Side.MAKER) == Decimal("0.85")   # mid
    assert fill_price(quote, Side.TAKER) == Decimal("0.86")   # ask

    row = CalibrationRow(
        ticker="M", event_ticker="E-1", series_ticker="SAGAWARDACTR",
        group=CategoryGroup.ECONOMICS, band=HorizonBand.H3,
        lead_seconds=int(timedelta(days=3).total_seconds()), price=0.85, label=1,
        settlement_epoch=int(contract.settlement_ts.timestamp()),
    )
    costed = attach_returns([row], {"M": contract}, Side.MAKER)
    assert len(costed) == 1
    assert costed[0].fill_price == Decimal("0.85")
    assert costed[0].fee == Decimal("0.00")
    assert costed[0].net_return_per_dollar == (Decimal("0.15") / Decimal("0.85"))


def test_net_return_validates_fill_price() -> None:
    with pytest.raises(ValueError):
        net_favorite_return_per_dollar(Decimal("0"), 1, Side.MAKER, None)
