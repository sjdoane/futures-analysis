"""Tests for the series/category enrichment join."""

from __future__ import annotations

from datetime import UTC, datetime

from kalshi_flb.analysis.enrich import (
    enrich_contract,
    enrich_population,
    match_series_key,
    series_prefix_from_event,
)
from kalshi_flb.categories import CategoryGroup
from kalshi_flb.records import Outcome, ResolvedContract

_SERIES_MAP = {
    "KXCPI": {"category": "Economics"},
    "SAGAWARDACTR": {"category": "Entertainment"},
    "KXINX": {"category": "Financials"},
}


def _contract(ticker: str, event: str) -> ResolvedContract:
    t = datetime(2024, 6, 1, tzinfo=UTC)
    return ResolvedContract(
        ticker=ticker,
        event_ticker=event,
        series_ticker=None,
        raw_category=None,
        market_type="binary",
        status="finalized",
        result=Outcome.YES,
        open_time=t,
        close_time=t,
        settlement_ts=t,
        settlement_timer_seconds=None,
        settlement_value=None,
        volume=None,
        open_interest=None,
    )


def test_series_prefix_first_dash() -> None:
    assert series_prefix_from_event("SAGAWARDACTR-24") == "SAGAWARDACTR"
    assert series_prefix_from_event("KXNFLGAME-24SEP08") == "KXNFLGAME"
    assert series_prefix_from_event("KXCPI-24DEC-T3.2") == "KXCPI"  # multi-dash suffix
    assert series_prefix_from_event("NODASH") == "NODASH"  # no dash -> as-is
    assert series_prefix_from_event("") is None
    assert series_prefix_from_event(None) is None


def test_enrich_matched_category() -> None:
    enr = enrich_contract(_contract("KXCPI-24DEC-T1", "KXCPI-24DEC"), _SERIES_MAP)
    assert enr.series_ticker == "KXCPI"
    assert enr.category is CategoryGroup.ECONOMICS
    assert enr.matched is True


def test_enrich_unmatched_keeps_prefix_for_fee_routing() -> None:
    # An unmatched series still carries its derived prefix (so fee routing can
    # recognise a listed fee series), but maps to OTHER and matched=False.
    enr = enrich_contract(_contract("KXNOPE-24-A", "KXNOPE-24"), _SERIES_MAP)
    assert enr.series_ticker == "KXNOPE"
    assert enr.category is CategoryGroup.OTHER
    assert enr.matched is False


def test_dashed_series_key_recovered() -> None:
    # A dashed series key (GAS-MONTH) must be recovered from its event ticker via
    # longest-key matching, NOT mis-split to its first dash "GAS" (L5).
    smap = {"GAS": {"category": "Economics"}, "GAS-MONTH": {"category": "Commodities"}}
    assert match_series_key("GAS-MONTH-24DEC", smap) == "GAS-MONTH"   # longest wins
    assert match_series_key("GAS-24DEC", smap) == "GAS"
    enr = enrich_contract(_contract("GAS-MONTH-24DEC-T1", "GAS-MONTH-24DEC"), smap)
    assert enr.series_ticker == "GAS-MONTH"
    assert enr.category is CategoryGroup.FINANCIALS   # Commodities -> Financials
    assert enr.matched is True


def test_enrich_empty_event() -> None:
    enr = enrich_contract(_contract("X", ""), _SERIES_MAP)
    assert enr.series_ticker is None
    assert enr.category is CategoryGroup.OTHER
    assert enr.matched is False


def test_enrich_population_audit() -> None:
    contracts = [
        _contract("KXCPI-1", "KXCPI-24"),       # matched
        _contract("SAG-1", "SAGAWARDACTR-24"),  # matched
        _contract("KXNOPE-1", "KXNOPE-24"),     # unmatched
        _contract("NOEVT", ""),                 # no event
    ]
    by_ticker, audit = enrich_population(contracts, _SERIES_MAP)
    assert audit.n_total == 4
    assert audit.n_matched == 2
    assert audit.n_unmatched == 1
    assert audit.n_no_event == 1
    assert audit.match_rate == 0.5
    assert by_ticker["KXCPI-1"].category is CategoryGroup.ECONOMICS
