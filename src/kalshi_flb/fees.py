"""Kalshi per-fill trading fee model.

The fee is `round_up_to_cent(k * C * P * (1 - P))` per fill, where C is the
number of contracts in the fill, P is the price in dollars, and k is the
coefficient for the side and series (from `fee_schedule.rule_for_series`). The
round-up is per fill, not per order, so a multi-fill order pays the sum of
per-fill ceilings; the 1-cent floor dominates small fills.

The schedule (effective Feb 5, 2026) is confirmed from the official PDF; see
`fee_schedule.py` and reference/fee-schedule-2026-02-05.md. The load-bearing
fact: the maker fee is the exception, not the rule, so most markets have a FREE
maker side (maker coefficient 0) and only the listed series charge it.
"""

from __future__ import annotations

from decimal import ROUND_CEILING, Decimal
from enum import Enum

from .fee_schedule import EFFECTIVE_DATE, FeeRule, rule_for_series

__all__ = ["Side", "EFFECTIVE_DATE", "coefficient", "fee_for_fill", "fee_for_order"]


class Side(Enum):
    """Whether the fill took liquidity (taker) or provided it (maker)."""

    TAKER = "taker"
    MAKER = "maker"


def coefficient(side: Side, series_ticker: str | None) -> Decimal:
    """Return the fee coefficient k for a side and series (0 means free)."""
    rule: FeeRule = rule_for_series(series_ticker)
    return rule.taker if side is Side.TAKER else rule.maker


def fee_for_fill(
    contracts: Decimal,
    price_dollars: Decimal,
    side: Side,
    series_ticker: str | None = None,
) -> Decimal:
    """Fee in dollars for a single fill, rounded UP to the next cent.

    `fee = ceil_to_cent(k * contracts * P * (1 - P))`. A zero coefficient (a
    free maker side, or a no-fee series) yields a zero fee with no spurious
    1-cent floor. Per-fill rounding is the dominant cost for small fills, so
    callers modeling a multi-fill order call this once per fill and sum.

    Raises ValueError if price is outside [0, 1] or contracts is negative.
    """
    if not (Decimal(0) <= price_dollars <= Decimal(1)):
        raise ValueError(f"price_dollars must be in [0, 1]; got {price_dollars}")
    if contracts < 0:
        raise ValueError(f"contracts must be non-negative; got {contracts}")
    k = coefficient(side, series_ticker)
    raw = k * contracts * price_dollars * (Decimal(1) - price_dollars)
    if raw == 0:
        return Decimal("0.00")
    return raw.quantize(Decimal("0.01"), rounding=ROUND_CEILING)


def fee_for_order(
    fills: list[tuple[Decimal, Decimal]],
    side: Side,
    series_ticker: str | None = None,
) -> Decimal:
    """Total fee for an order executed as a list of (contracts, price) fills.

    Each fill rounds up independently, so this can exceed the fee computed on
    the aggregate notional (the per-fill round-up bite).
    """
    return sum(
        (fee_for_fill(c, p, side, series_ticker) for c, p in fills),
        Decimal("0.00"),
    )
