"""Kalshi favorite-longshot-bias study: data layer (Phase 1).

A research sibling of the pit-backtest equity engine. Phase 1 provides the
lookahead-safe, survivorship-audited data layer; later phases add calibration
measurement, the cost model, the strategy, and the honest validation, reusing
the engine's statistics layer by import.
"""

from __future__ import annotations

from .categories import CategoryGroup, to_group
from .fee_schedule import EFFECTIVE_DATE, FeeRule, rule_for_series
from .fees import Side, coefficient, fee_for_fill, fee_for_order
from .horizons import HorizonBand, band_for_lead_time
from .records import Candle, Outcome, OutcomeNotAvailableError, ResolvedContract
from .survivorship import SurvivorshipAudit, fillable_at, partition

__all__ = [
    "CategoryGroup",
    "to_group",
    "EFFECTIVE_DATE",
    "FeeRule",
    "rule_for_series",
    "Side",
    "coefficient",
    "fee_for_fill",
    "fee_for_order",
    "HorizonBand",
    "band_for_lead_time",
    "Candle",
    "Outcome",
    "OutcomeNotAvailableError",
    "ResolvedContract",
    "SurvivorshipAudit",
    "fillable_at",
    "partition",
]
