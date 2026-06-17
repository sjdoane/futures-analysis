"""Tests for the entry-time model, fillability, and the calibration panel."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from kalshi_flb.analysis.enrich import SeriesEnrichment
from kalshi_flb.analysis.load import GateWindowViolation
from kalshi_flb.analysis.panel import (
    PRIMARY_LEAD,
    build_panel,
    entry_decision_time,
)
from kalshi_flb.categories import CategoryGroup
from kalshi_flb.horizons import HorizonBand
from kalshi_flb.records import Candle, Outcome, ResolvedContract

_OPEN = datetime(2024, 6, 1, 12, 0, tzinfo=UTC)
_CLOSE = datetime(2024, 6, 14, 12, 0, tzinfo=UTC)
_SETTLE = datetime(2024, 6, 15, 12, 0, tzinfo=UTC)
# Entry decision time for the 3-day primary lead.
_T3 = _CLOSE - timedelta(days=3)  # 2024-06-11T12:00


def _candle(ts: datetime, bid: str | None, ask: str | None) -> Candle:
    return Candle(
        ts=ts,
        yes_bid=Decimal(bid) if bid is not None else None,
        yes_ask=Decimal(ask) if ask is not None else None,
    )


def _contract(
    ticker: str, event: str, candles: tuple[Candle, ...], result: Outcome = Outcome.YES
) -> ResolvedContract:
    return ResolvedContract(
        ticker=ticker, event_ticker=event, series_ticker=None, raw_category=None,
        market_type="binary", status="finalized", result=result,
        open_time=_OPEN, close_time=_CLOSE, settlement_ts=_SETTLE,
        settlement_timer_seconds=None, settlement_value=None, volume=Decimal("100"),
        open_interest=None, candles=candles,
    )


def _enr(ticker: str) -> dict[str, SeriesEnrichment]:
    enr = SeriesEnrichment(series_ticker="KXCPI", category=CategoryGroup.ECONOMICS, matched=True)
    return {ticker: enr}


def test_entry_decision_time() -> None:
    c = _contract("M", "E-1", ())
    assert entry_decision_time(c, timedelta(days=3)) == _T3
    # A lead longer than the market life lands at or before open -> raises.
    with pytest.raises(ValueError):
        entry_decision_time(c, timedelta(days=45))


def test_panel_picks_pre_decision_two_sided_mid() -> None:
    # Two-sided mid 0.85 at 10:00 (before t=12:00); a later 14:00 candle with a
    # different mid must NOT be selected (lookahead).
    candles = (
        _candle(_T3 - timedelta(hours=2), "0.84", "0.86"),   # mid 0.85, before t -> picked
        _candle(_T3 + timedelta(hours=2), "0.90", "0.92"),   # after t -> excluded
    )
    c = _contract("M", "E-1", candles)
    rows, audits = build_panel([c], _enr("M"), leads=[PRIMARY_LEAD])
    assert len(rows) == 1
    row = rows[0]
    assert row.price == pytest.approx(0.85)        # the pre-decision mid, not 0.91
    assert row.band is HorizonBand.H3
    assert row.label == 1                          # YES
    assert row.group is CategoryGroup.ECONOMICS
    assert row.settlement_epoch == int(_SETTLE.timestamp())
    audits[0].check()
    assert audits[0].n_fillable == 1


def test_panel_drops_empty_event_and_classifies() -> None:
    fillable = _contract("FILL", "E-1", (_candle(_T3 - timedelta(hours=1), "0.84", "0.86"),))
    one_sided = _contract("ONE", "E-2", (_candle(_T3 - timedelta(hours=1), "0.84", None),))
    empty_evt = _contract("EMPTY", "", (_candle(_T3 - timedelta(hours=1), "0.84", "0.86"),))
    enr = {
        "FILL": SeriesEnrichment("KXCPI", CategoryGroup.ECONOMICS, True),
        "ONE": SeriesEnrichment("KXCPI", CategoryGroup.ECONOMICS, True),
        "EMPTY": SeriesEnrichment("KXCPI", CategoryGroup.ECONOMICS, True),
    }
    rows, audits = build_panel([fillable, one_sided, empty_evt], enr, leads=[PRIMARY_LEAD])
    a = audits[0]
    assert a.n_traded == 3
    assert a.n_fillable == 1
    assert a.n_drop_one_sided == 1
    assert a.n_drop_empty_event == 1
    assert a.n_drop_coverage_gap == 0
    a.check()
    assert {r.ticker for r in rows} == {"FILL"}


def test_panel_coverage_gap_for_too_long_lead() -> None:
    # The 45-day lead lands before open -> coverage gap (the market did not exist).
    c = _contract("M", "E-1", (_candle(_T3, "0.84", "0.86"),))
    rows, audits = build_panel([c], _enr("M"), leads=[timedelta(days=45)])
    assert rows == []
    assert audits[0].n_drop_coverage_gap == 1
    audits[0].check()


def test_panel_label_reflects_outcome() -> None:
    candles = (_candle(_T3 - timedelta(hours=1), "0.10", "0.12"),)
    c = _contract("M", "E-1", candles, result=Outcome.NO)
    rows, _ = build_panel([c], _enr("M"), leads=[PRIMARY_LEAD])
    assert rows[0].label == 0  # NO


def test_panel_raises_on_validation_window_settlement() -> None:
    # Validation-fence layer 2 (an explicit raise, not a strippable assert): a
    # fillable contract that settles in the reserved validation window must raise
    # GateWindowViolation rather than emit a panel row (L3).
    close = datetime(2025, 5, 31, 12, tzinfo=UTC)   # validation window
    t = close - timedelta(days=3)
    contract = ResolvedContract(
        ticker="LEAK", event_ticker="E-1", series_ticker=None, raw_category=None,
        market_type="binary", status="finalized", result=Outcome.YES,
        open_time=datetime(2025, 4, 1, tzinfo=UTC), close_time=close,
        settlement_ts=datetime(2025, 6, 1, 12, tzinfo=UTC), settlement_timer_seconds=None,
        settlement_value=None, volume=Decimal("100"), open_interest=None,
        candles=(_candle(t - timedelta(hours=1), "0.84", "0.86"),),
    )
    with pytest.raises(GateWindowViolation):
        build_panel([contract], _enr("LEAK"), leads=[PRIMARY_LEAD])
