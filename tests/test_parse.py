"""Parsing tests against the real-schema sample payloads."""

from __future__ import annotations

from datetime import UTC
from decimal import Decimal
from typing import Any

from kalshi_flb.categories import CategoryGroup, to_group
from kalshi_flb.parse import parse_market
from kalshi_flb.records import Outcome


def test_parse_real_traded_market(payload_by_ticker: dict[str, dict[str, Any]]) -> None:
    c = parse_market(payload_by_ticker["KXPGA3BALL-RBCO26R2MGREDMCCBCAU-MGRE"])
    assert c.result is Outcome.NO
    assert c.is_labeled
    assert c.market_type == "binary"
    # dollars/fp parsed to Decimal, exact
    assert c.settlement_value == Decimal("0.0000")
    assert c.volume == Decimal("483.50")
    assert c.open_interest == Decimal("483.50")
    # timestamps tz-aware UTC, settlement strictly after close (the gap)
    assert c.close_time is not None and c.settlement_ts is not None
    assert c.close_time.tzinfo == UTC
    assert c.settlement_ts > c.close_time
    assert c.series_ticker == "KXPGA3BALL"
    assert to_group(c.raw_category) is CategoryGroup.SPORTS


def test_parse_active_market_has_no_settlement(
    payload_by_ticker: dict[str, dict[str, Any]],
) -> None:
    c = parse_market(payload_by_ticker["KXACTIVE-1"])
    assert not c.is_finalized
    assert c.settlement_ts is None
    assert not c.has_timeline
    # empty result string parses to VOID (not a 0/1 label)
    assert c.result is Outcome.VOID


def test_parse_void_market(payload_by_ticker: dict[str, dict[str, Any]]) -> None:
    c = parse_market(payload_by_ticker["KXVOID-1"])
    assert c.result is Outcome.VOID
    assert not c.is_labeled


def test_unknown_category_maps_to_other() -> None:
    assert to_group(None) is CategoryGroup.OTHER
    assert to_group("Llamas") is CategoryGroup.OTHER


def test_crypto_is_its_own_group_not_financials() -> None:
    # METHODOLOGY section 8 stratifies crypto separately from financials.
    assert to_group("Crypto") is CategoryGroup.CRYPTO
    assert to_group("Financials") is CategoryGroup.FINANCIALS
    assert CategoryGroup.CRYPTO is not CategoryGroup.FINANCIALS


def test_unknown_result_maps_to_unknown_not_crash() -> None:
    payload = {
        "ticker": "KX-NOVEL",
        "status": "finalized",
        "result": "partial",  # a drifted result value not in the known set
        "close_time": "2026-01-01T00:00:00Z",
        "settlement_ts": "2026-01-01T03:00:00Z",
    }
    c = parse_market(payload)
    assert c.result is Outcome.UNKNOWN
    assert not c.is_labeled


def test_empty_money_strings_parse_to_none() -> None:
    payload = {
        "ticker": "KX-EMPTY",
        "status": "active",
        "result": "",
        "settlement_value_dollars": "",
        "volume_fp": "",
        "open_interest_fp": "",
    }
    c = parse_market(payload)  # must not raise on empty money strings
    assert c.settlement_value is None
    assert c.volume is None
    assert c.open_interest is None
