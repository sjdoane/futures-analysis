"""The entry-time model, fillability, and the calibration panel (Module 2c).

The single place the as-of composition lives, so the lookahead invariant is
enforced and tested once. For each (fillable contract, lead) it computes the
entry decision time `t = close_time - lead`, reads the prevailing two-sided mid
`price_as_of(t)` (the calibration price AND the maker fill), and the settlement
label `label_at(settlement_ts)`, emitting one `CalibrationRow`. The lead grid is
frozen in PRE_REGISTRATION section 3 (one representative lead per horizon band).

Lookahead invariants (all enforced here, tested in test_analysis_panel.py):
- entry price strictly pre-decision: `price_as_of(t)` returns the largest-ts <= t
  two-sided candle; `t = close - lead < close`. No path scan, no first touch.
- label strictly post-settlement: `label_at(settlement_ts)` routes through the
  outcome barrier; `settlement_ts > t` is asserted per emitted row.
- the reserved validation window cannot leak: `settlement_epoch <=
  GATE_WINDOW.max_ts` is re-asserted per emitted row (the second defense layer).
- event clustering is never polluted: a row with an empty `event_ticker` is
  dropped and counted, never merged into a giant pseudo-cluster.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from kalshi_flb.analysis.enrich import SeriesEnrichment
from kalshi_flb.analysis.load import GATE_WINDOW, GateWindowViolation
from kalshi_flb.categories import CategoryGroup
from kalshi_flb.horizons import HorizonBand, band_for_lead_time
from kalshi_flb.records import ResolvedContract

# The frozen representative lead per horizon band (PRE_REGISTRATION section 3,
# amendment 2026-06-16). One round value interior to each band so the realized
# band assignment is unambiguous and constant per (contract, band).
LEAD_GRID: tuple[timedelta, ...] = (
    timedelta(minutes=30),  # H1
    timedelta(hours=6),     # H2
    timedelta(days=3),      # H3 (primary)
    timedelta(days=14),     # H4
    timedelta(days=45),     # H5
)
PRIMARY_LEAD = timedelta(days=3)  # H3


@dataclass(frozen=True)
class CalibrationRow:
    """One (fillable contract, lead) observation for the calibration panel."""

    ticker: str
    event_ticker: str          # the cluster id (guaranteed non-empty)
    series_ticker: str | None  # for fee routing
    group: CategoryGroup
    band: HorizonBand
    lead_seconds: int
    price: float               # p = price_as_of(close - lead), the two-sided mid
    label: int                 # y = label_at(settlement_ts), gated
    settlement_epoch: int


@dataclass(frozen=True)
class FillabilityAudit:
    """Per-lead fillability accounting (the buckets partition the traded set)."""

    lead_seconds: int
    n_traded: int
    n_fillable: int
    n_drop_coverage_gap: int   # no candle at or before close - lead (data gap / too short)
    n_drop_one_sided: int      # candle present but one-sided (thin book)
    n_drop_empty_event: int    # event_ticker == "" -> dropped to protect clustering
    n_drop_anomaly: int        # inverted timeline or entry decision in the validation window

    def check(self) -> None:
        total = (
            self.n_fillable
            + self.n_drop_coverage_gap
            + self.n_drop_one_sided
            + self.n_drop_empty_event
            + self.n_drop_anomaly
        )
        if total != self.n_traded:
            raise ValueError(
                f"fillability buckets do not sum to n_traded ({total} != {self.n_traded})"
            )


def entry_decision_time(contract: ResolvedContract, lead: timedelta) -> datetime:
    """The entry decision time `t = close_time - lead`.

    Raises ValueError if `close_time` is missing or `t` is at or before the
    market open (the contract did not exist that far before close, so the band
    is unsupported). This `t` is the ONLY time fed to `price_as_of`.
    """
    if lead <= timedelta(0):
        raise ValueError(f"lead must be positive; got {lead}")
    if contract.close_time is None:
        raise ValueError(f"{contract.ticker}: no close_time; entry time undefined")
    t = contract.close_time - lead
    if contract.open_time is not None and t <= contract.open_time:
        raise ValueError(
            f"{contract.ticker}: entry time {t.isoformat()} is at or before open "
            f"{contract.open_time.isoformat()} (lead {lead} exceeds the market life)"
        )
    return t


def _drop_reason(contract: ResolvedContract, t: datetime) -> str:
    """Classify an unfillable entry: 'coverage_gap' (no candle at all by t) vs
    'one_sided' (candles exist by t but none two-sided)."""
    has_any = any(c.ts <= t for c in contract.candles)
    return "one_sided" if has_any else "coverage_gap"


def build_panel(
    contracts: list[ResolvedContract],
    enrichment: dict[str, SeriesEnrichment],
    leads: Sequence[timedelta] = LEAD_GRID,
) -> tuple[list[CalibrationRow], list[FillabilityAudit]]:
    """Build the calibration panel across the frozen lead grid.

    One `CalibrationRow` per (fillable contract, lead). Drops are classified and
    counted per lead; the audit buckets partition the traded set. The contracts
    must already have candles attached (`candles.attach_candles`).
    """
    rows: list[CalibrationRow] = []
    audits: list[FillabilityAudit] = []

    for lead in leads:
        lead_seconds = int(lead.total_seconds())
        n_fillable = 0
        n_gap = 0
        n_one_sided = 0
        n_empty_event = 0
        n_anomaly = 0

        for contract in contracts:
            event = contract.event_ticker
            if not event:
                n_empty_event += 1
                continue
            if contract.close_time is None or contract.settlement_ts is None:
                n_gap += 1
                continue
            # Validation-fence layer 2 (explicit raise, not a strippable assert):
            # a contract that SETTLES past the gate window can only reach here via
            # a loader bug, so it raises.
            settlement_epoch = int(contract.settlement_ts.timestamp())
            if settlement_epoch > GATE_WINDOW.max_ts:
                raise GateWindowViolation(
                    f"{contract.ticker}: settlement epoch {settlement_epoch} exceeds the "
                    f"gate window (validation-window leak into the panel)"
                )
            t = contract.close_time - lead
            if contract.open_time is not None and t <= contract.open_time:
                n_gap += 1  # the market was not open this far before close
                continue
            # Anomalous-timeline DROPS (real data quirks, counted, never aborting):
            # an inverted timeline (settlement at or before the entry) cannot be
            # held to settlement, and an entry time past the gate window (an
            # anomalous late close on an early-settling market) would read
            # reserved validation-period prices. Both are dropped and counted.
            if contract.settlement_ts <= t or int(t.timestamp()) > GATE_WINDOW.max_ts:
                n_anomaly += 1
                continue
            price = contract.price_as_of(t)
            if price is None:
                if _drop_reason(contract, t) == "coverage_gap":
                    n_gap += 1
                else:
                    n_one_sided += 1
                continue
            label = contract.label_at(contract.settlement_ts)

            enr = enrichment.get(contract.ticker)
            group = enr.category if enr is not None else CategoryGroup.OTHER
            series_ticker = enr.series_ticker if enr is not None else None
            rows.append(
                CalibrationRow(
                    ticker=contract.ticker,
                    event_ticker=event,
                    series_ticker=series_ticker,
                    group=group,
                    band=band_for_lead_time(lead),
                    lead_seconds=lead_seconds,
                    price=float(price),
                    label=label,
                    settlement_epoch=settlement_epoch,
                )
            )
            n_fillable += 1

        audit = FillabilityAudit(
            lead_seconds=lead_seconds,
            n_traded=len(contracts),
            n_fillable=n_fillable,
            n_drop_coverage_gap=n_gap,
            n_drop_one_sided=n_one_sided,
            n_drop_empty_event=n_empty_event,
            n_drop_anomaly=n_anomaly,
        )
        audit.check()
        audits.append(audit)

    return rows, audits
