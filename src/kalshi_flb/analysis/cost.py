"""Net-of-cost favorite-side per-dollar return (Module 3).

The kill gate scores whether the favorite-end edge survives costs, so each
calibration row is mapped to the realized net return of buying the favorite side
(YES) at the entry quote and holding to settlement, net of the per-fill fee
(fees.py), the bid-ask spread (taker pays it, maker is modeled at the mid), and
the (1-p) capital accounting (return per dollar of capital committed). A single
fill at entry; settlement pays $1 or $0 with no exit fill, so the fee is charged
exactly once.

The arithmetic is pinned in PRE_REGISTRATION (amendment 2026-06-16) and in the
worked examples in test_analysis_cost.py:
- capital committed per contract = the fill price (the most you can lose). This
  IS the (1-p) accounting: a favorite priced p commits p to win (1-p) gross, so
  the per-dollar edge is small precisely where p is extreme.
- net return per dollar = (payoff - fill_price - fee) / fill_price.
- TAKER fill = yes_ask (crosses the spread); MAKER fill = mid (the resting buy's
  modeled "no worse than mid" capture; the non-fill-probability haircut is a
  Phase 3/4 quantity, NOT applied at the gate, so the maker number is an UPPER
  bound and is reported as such).

The spread and the calibration price come from the IDENTICAL candle that
`price_as_of` selects (the shared `_latest_two_sided` scan), asserted in
`entry_quote_at`, so there is no second as-of with a different rule.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal

from kalshi_flb.analysis.panel import CalibrationRow
from kalshi_flb.fees import Side, fee_for_fill
from kalshi_flb.records import Candle, ResolvedContract

_TWO = Decimal(2)


@dataclass(frozen=True)
class CandleQuote:
    """The two-sided quote at the entry candle."""

    yes_bid: Decimal
    yes_ask: Decimal
    mid: Decimal
    half_spread: Decimal


@dataclass(frozen=True)
class CostedRow:
    """A calibration row with its modeled fill, fee, and net per-dollar return."""

    row: CalibrationRow
    fill_price: Decimal
    fee: Decimal
    net_return_per_dollar: Decimal


def _latest_two_sided(contract: ResolvedContract, t: datetime) -> Candle | None:
    """The candle with the largest ts <= t that carries a two-sided quote.

    The SAME selection rule as `records.price_as_of` (order-independent, `>=` on
    ties), so the spread quote and the calibration price come from one candle.
    """
    best: Candle | None = None
    best_ts: datetime | None = None
    for candle in contract.candles:
        if candle.ts > t:
            continue
        if candle.two_sided_mid() is None:
            continue
        if best_ts is None or candle.ts >= best_ts:
            best_ts = candle.ts
            best = candle
    return best


def entry_quote_at(contract: ResolvedContract, t: datetime) -> CandleQuote | None:
    """The two-sided quote at the entry candle, or None when unfillable.

    Asserts the candle's mid equals `contract.price_as_of(t)` so the cost layer
    and the calibration panel measure the identical object.
    """
    candle = _latest_two_sided(contract, t)
    if candle is None:
        return None
    assert candle.yes_bid is not None and candle.yes_ask is not None
    mid = candle.two_sided_mid()
    assert mid is not None and mid == contract.price_as_of(t), (
        "the cost quote candle must be the same one price_as_of selects"
    )
    return CandleQuote(
        yes_bid=candle.yes_bid,
        yes_ask=candle.yes_ask,
        mid=mid,
        half_spread=(candle.yes_ask - candle.yes_bid) / _TWO,
    )


def fill_price(quote: CandleQuote, fill: Side) -> Decimal:
    """The modeled fill price: taker crosses to the ask, maker rests at the mid."""
    return quote.yes_ask if fill is Side.TAKER else quote.mid


def net_favorite_return_per_dollar(
    fill_px: Decimal, label: int, fill: Side, series_ticker: str | None
) -> tuple[Decimal, Decimal]:
    """Return (net_return_per_dollar, fee) for one YES contract held to settlement.

    payoff = 1 on YES (label 1), 0 on NO; fee = one per-fill fee at `fill_px`;
    net = (payoff - fill_px - fee) / fill_px. `fill_px` must be in (0, 1].
    """
    if not (Decimal(0) < fill_px <= Decimal(1)):
        raise ValueError(f"fill_px must be in (0, 1]; got {fill_px}")
    payoff = Decimal(1) if label == 1 else Decimal(0)
    fee = fee_for_fill(Decimal(1), fill_px, fill, series_ticker)
    net = (payoff - fill_px - fee) / fill_px
    return net, fee


def attach_returns(
    rows: list[CalibrationRow],
    contracts_by_ticker: dict[str, ResolvedContract],
    fill: Side,
) -> list[CostedRow]:
    """Map each calibration row to its costed net return for the chosen fill side.

    Re-derives the entry quote at the row's lead so the fee uses the per-series
    rule and the spread comes from the entry candle. A row whose quote cannot be
    re-derived (should not happen, since the panel already found a two-sided
    quote) is skipped defensively.
    """
    out: list[CostedRow] = []
    for row in rows:
        contract = contracts_by_ticker.get(row.ticker)
        if contract is None or contract.close_time is None:
            continue
        t = contract.close_time - timedelta(seconds=row.lead_seconds)
        quote = entry_quote_at(contract, t)
        if quote is None:
            continue
        fill_px = fill_price(quote, fill)
        net, fee = net_favorite_return_per_dollar(fill_px, row.label, fill, row.series_ticker)
        out.append(CostedRow(row=row, fill_price=fill_px, fee=fee, net_return_per_dollar=net))
    return out
