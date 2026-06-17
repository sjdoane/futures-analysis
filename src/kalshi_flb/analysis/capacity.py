"""Criterion-3 capacity: the volume-participation proxy (Module 4b).

Candlesticks carry per-candle traded `volume` but NOT live order-book depth, so
the only computable cap is the volume-participation cap: a fraction (0.10,
PRE_REGISTRATION section 8) of the market's average daily volume. The depth cap
(0.25 of displayed size), the per-series position limit, and the square-root
market impact require the order-book endpoint and are deferred to Phase 3.

The criterion-3 verdict is therefore asymmetric and must be stated as such: the
true ceiling is `min(volume cap, depth cap, position limit)`, so a volume-proxy
ceiling BELOW the minimum-viable size is a ROBUST kill (the true ceiling is at
most the proxy), while a volume-proxy ceiling ABOVE it is PROVISIONAL (depth or
the position limit could still bind). The long-tail markets where the FLB is
largest are also the thinnest, so the proxy is conservative exactly where it
matters.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from kalshi_flb.analysis.candles import CandleStats

# PRE_REGISTRATION section 8: the participation fraction of average daily volume.
PARTICIPATION_FRACTION = 0.10
# PRE_REGISTRATION section 9 criterion 3 / section 10: the minimum-viable size.
MIN_VIABLE_CONTRACTS = 200


@dataclass(frozen=True)
class CapacityCap:
    """The computable (volume-only) capacity cap for one market, in contracts."""

    ticker: str
    adv: float                      # average daily traded volume (contracts/day)
    volume_cap: float               # PARTICIPATION_FRACTION * adv
    ceiling: float                  # = volume_cap (the only computable cap)
    depth_deferred: bool            # always True (Phase 3)
    position_limit_deferred: bool   # always True (Phase 3)

    @property
    def below_min_viable(self) -> bool:
        """Whether the (optimistic, volume-only) ceiling is below 200 contracts.

        A True here is a ROBUST kill signal: the true ceiling (min of volume,
        depth, position limit) is at most this proxy, so it is also below 200.
        """
        return self.ceiling < MIN_VIABLE_CONTRACTS


def per_market_capacity(
    ticker: str,
    stats: Sequence[CandleStats],
    open_time: datetime | None,
    close_time: datetime | None,
) -> CapacityCap:
    """The volume-participation cap from the per-candle volumes.

    ADV = total candle volume over the market's tradeable life divided by the
    tradeable days (open_time..close_time, floored at 1 day). The ceiling is the
    volume cap alone; depth and the position limit are flagged deferred.
    """
    total_volume = 0.0
    for s in stats:
        if s.volume is not None:
            total_volume += float(s.volume)
    if open_time is not None and close_time is not None and close_time > open_time:
        days = (close_time - open_time).total_seconds() / 86400.0
    else:
        days = 1.0
    days = max(1.0, days)
    adv = total_volume / days
    volume_cap = PARTICIPATION_FRACTION * adv
    return CapacityCap(
        ticker=ticker,
        adv=adv,
        volume_cap=volume_cap,
        ceiling=volume_cap,
        depth_deferred=True,
        position_limit_deferred=True,
    )


@dataclass(frozen=True)
class CapacitySummary:
    """Aggregate capacity over a set of markets (for criterion 3)."""

    n_markets: int
    n_below_min_viable: int
    frac_below_min_viable: float
    median_ceiling: float


def summarize_capacity(caps: Sequence[CapacityCap]) -> CapacitySummary:
    """Fraction of markets whose volume-proxy ceiling is below the minimum size."""
    n = len(caps)
    if n == 0:
        return CapacitySummary(0, 0, 0.0, 0.0)
    below = sum(1 for c in caps if c.below_min_viable)
    ceilings = sorted(c.ceiling for c in caps)
    mid = n // 2
    median = ceilings[mid] if n % 2 == 1 else (ceilings[mid - 1] + ceilings[mid]) / 2.0
    return CapacitySummary(
        n_markets=n,
        n_below_min_viable=below,
        frac_below_min_viable=below / n,
        median_ceiling=median,
    )
