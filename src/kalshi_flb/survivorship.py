"""Survivorship and fillable-universe filters with an audit invariant.

Implements METHODOLOGY section 3.3 and PRE_REGISTRATION.md section 6.

Two stages, because the two-sided-quote requirement is entry-time-dependent:

1. `partition` (no entry time needed): keeps only finalized YES/NO contracts
   that have a settlement timeline, and within those splits the `traded`
   subset (positive volume). Every input contract lands in exactly one
   bucket, which the audit invariant checks. The `traded` set is NOT yet the
   primary calibration population: it is the volume gate only.

2. `fillable_at` (needs the per-horizon entry time): applies the second
   pre-registered conjunct, a two-sided quote at the entry lead time
   (`price_as_of(t) is not None`). The result is the PRIMARY calibration
   population. This is separate because the entry time is a horizon-stratum
   choice not known at ingest.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from .records import Outcome, ResolvedContract


@dataclass(frozen=True)
class SurvivorshipAudit:
    """Counts for every filter stage. The buckets partition the input.

    The invariant verifies the bucket arithmetic is internally complete (no
    contract is silently lost inside `partition`). It does NOT by itself
    detect an upstream loss such as a dropped page or a duplicate ticker
    across the historical and live pulls; the loader is responsible for
    reconciling the pulled-row count against `total`.
    """

    total: int
    not_finalized: int
    void: int
    scalar: int
    unknown: int
    missing_timeline: int
    labeled: int
    traded: int
    never_traded: int

    def check_invariant(self) -> None:
        """Raise if the buckets do not exactly partition the input."""
        top = (
            self.labeled
            + self.not_finalized
            + self.void
            + self.scalar
            + self.unknown
            + self.missing_timeline
        )
        if top != self.total:
            raise ValueError(
                "survivorship audit: top-level buckets do not sum to total "
                f"({top} != {self.total})"
            )
        if self.traded + self.never_traded != self.labeled:
            raise ValueError(
                "survivorship audit: traded buckets do not sum to labeled "
                f"({self.traded}+{self.never_traded} != {self.labeled})"
            )


def classify(contract: ResolvedContract) -> str:
    """The top-level survivorship bucket for one contract.

    Returns one of: not_finalized, void, scalar, unknown, missing_timeline,
    labeled. Shared by `partition` (in-memory) and the streaming series ingest
    so both bucket identically.
    """
    if not contract.is_finalized:
        return "not_finalized"
    if contract.result is Outcome.VOID:
        return "void"
    if contract.result is Outcome.SCALAR:
        return "scalar"
    if contract.result not in (Outcome.YES, Outcome.NO):
        return "unknown"
    if not contract.has_timeline:
        return "missing_timeline"
    return "labeled"


def is_traded(contract: ResolvedContract) -> bool:
    """Whether a labeled contract has positive traded volume."""
    return contract.volume is not None and contract.volume > 0


def partition(
    contracts: list[ResolvedContract],
) -> tuple[list[ResolvedContract], list[ResolvedContract], SurvivorshipAudit]:
    """Partition contracts into (labeled, traded, audit).

    `labeled` is finalized, resolved YES/NO, and has a settlement timeline.
    `traded` is the subset of labeled with positive volume (the volume gate
    only, NOT the final fillable population; see `fillable_at`). The audit
    records every bucket and is invariant-checked before return.
    """
    counts = {b: 0 for b in ("not_finalized", "void", "scalar", "unknown", "missing_timeline")}
    labeled: list[ResolvedContract] = []
    traded: list[ResolvedContract] = []
    never_traded = 0

    for c in contracts:
        bucket = classify(c)
        if bucket != "labeled":
            counts[bucket] += 1
            continue
        labeled.append(c)
        if is_traded(c):
            traded.append(c)
        else:
            never_traded += 1

    audit = SurvivorshipAudit(
        total=len(contracts),
        not_finalized=counts["not_finalized"],
        void=counts["void"],
        scalar=counts["scalar"],
        unknown=counts["unknown"],
        missing_timeline=counts["missing_timeline"],
        labeled=len(labeled),
        traded=len(traded),
        never_traded=never_traded,
    )
    audit.check_invariant()
    return labeled, traded, audit


def fillable_at(
    traded: list[ResolvedContract],
    entry_time: Callable[[ResolvedContract], datetime],
) -> tuple[list[ResolvedContract], int]:
    """The primary calibration population: traded AND two-sided at entry.

    Applies the second pre-registered fillable conjunct: a two-sided quote at
    the per-contract entry time (`price_as_of(t) is not None`). `entry_time`
    maps a contract to its decision time for the chosen horizon stratum.
    Returns (fillable, dropped_no_two_sided_quote).
    """
    fillable: list[ResolvedContract] = []
    dropped = 0
    for c in traded:
        if c.price_as_of(entry_time(c)) is not None:
            fillable.append(c)
        else:
            dropped += 1
    return fillable, dropped
