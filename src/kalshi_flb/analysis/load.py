"""Stream the markets snapshot into the gate-window population (Module 1a).

The markets snapshot is ~3.6 GB, so it is streamed line by line, never loaded
whole. Each row is parsed (`parse_market`) and routed by its settlement time:
gate-window contracts are kept and partitioned (the existing survivorship
filters), everything else is counted and dropped.

The gate/validation split (METHODOLOGY 3.6, PRE_REGISTRATION 1) is enforced
STRUCTURALLY here, not by convention: a frozen `WindowBounds` is the single
source of truth, the loader keeps only gate-window contracts, and a
`GateWindowViolation` is raised if a reserved validation-window contract ever
survives into the kept set. This is the first of three defense-in-depth layers
(the panel re-asserts per row; the orchestrator refuses to run on a population
whose max settlement exceeds the gate window).
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from kalshi_flb.parse import parse_market
from kalshi_flb.records import ResolvedContract
from kalshi_flb.survivorship import SurvivorshipAudit, partition


@dataclass(frozen=True)
class WindowBounds:
    """An inclusive epoch-second settlement window."""

    min_ts: int
    max_ts: int

    def contains(self, epoch: int) -> bool:
        return self.min_ts <= epoch <= self.max_ts


# Frozen from PRE_REGISTRATION section 1. The gate window is the only span the
# kill gate is computed on; the validation window is reserved for Phase 4 and is
# exposed here ONLY for the negative (leak) assertion, never as a positive filter.
GATE_WINDOW = WindowBounds(
    min_ts=int(datetime(2023, 1, 1, tzinfo=UTC).timestamp()),
    max_ts=int(datetime(2024, 12, 31, 23, 59, 59, tzinfo=UTC).timestamp()),
)
VALIDATION_WINDOW = WindowBounds(
    min_ts=int(datetime(2025, 1, 1, tzinfo=UTC).timestamp()),
    max_ts=int(datetime(2026, 5, 31, 23, 59, 59, tzinfo=UTC).timestamp()),
)


class GateWindowViolation(RuntimeError):
    """Raised if a reserved validation-window contract survives the gate filter."""


@dataclass(frozen=True)
class GatePopulation:
    """The gate-window population with its survivorship and window provenance.

    `labeled` is the finalized YES/NO gate-window set (the all-finalized
    descriptive contrast); `traded` is its positive-volume subset (the candidate
    trading set that feeds the calibration panel). `audit` is the survivorship
    audit OF the gate-window subset. The two window counts record what was
    dropped for settling outside the gate window and, separately, what was seen
    in the reserved validation window.
    """

    labeled: list[ResolvedContract]
    traded: list[ResolvedContract]
    audit: SurvivorshipAudit
    n_window_dropped: int
    n_validation_window_seen: int

    @property
    def max_settlement_epoch(self) -> int:
        """The latest settlement epoch in the kept labeled set (0 if empty)."""
        best = 0
        for c in self.labeled:
            if c.settlement_ts is not None:
                best = max(best, int(c.settlement_ts.timestamp()))
        return best


def iter_snapshot_rows(snapshot_jsonl: Path) -> Iterator[dict[str, Any]]:
    """Stream raw market JSON rows (one object per line). Pure IO, no parsing.

    Blank lines and JSON-decode failures are skipped (a corrupt line must not
    abort a 1.6M-row stream); the caller's parse step counts malformed rows.
    """
    with snapshot_jsonl.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(row, dict):
                yield row


def _settlement_epoch(contract: ResolvedContract) -> int | None:
    if contract.settlement_ts is None:
        return None
    return int(contract.settlement_ts.timestamp())


def load_gate_population(
    snapshot_jsonl: Path, *, window: WindowBounds = GATE_WINDOW
) -> GatePopulation:
    """Stream the snapshot, keep only gate-window contracts, and partition them.

    A contract is routed by its settlement epoch: kept (and later partitioned)
    when inside `window`; counted in `n_validation_window_seen` when inside the
    reserved `VALIDATION_WINDOW`; counted in `n_window_dropped` otherwise
    (pre-window, the gap, or no settlement time). Only the gate-window contracts
    are held in memory, so the survivorship audit describes the gate-window
    subset. Raises `GateWindowViolation` if any kept contract somehow settles in
    the validation window (it cannot, by the filter; the assertion guards a
    future refactor that loosens it).

    `window` is parameterized only so fixtures can inject a tiny window; the
    leak assertion always uses the real `VALIDATION_WINDOW`.
    """
    gate_contracts: list[ResolvedContract] = []
    n_window_dropped = 0
    n_validation_window_seen = 0

    for row in iter_snapshot_rows(snapshot_jsonl):
        try:
            contract = parse_market(row)
        except (KeyError, ValueError):
            # A malformed row (e.g. no ticker) cannot be windowed; treat as
            # dropped rather than aborting the stream.
            n_window_dropped += 1
            continue
        epoch = _settlement_epoch(contract)
        if epoch is None:
            n_window_dropped += 1
            continue
        if window.contains(epoch):
            gate_contracts.append(contract)
        elif VALIDATION_WINDOW.contains(epoch):
            n_validation_window_seen += 1
        else:
            n_window_dropped += 1

    labeled, traded, audit = partition(gate_contracts)

    for c in labeled:
        epoch = _settlement_epoch(c)
        if epoch is not None and VALIDATION_WINDOW.contains(epoch):
            raise GateWindowViolation(
                f"{c.ticker}: settles in the reserved validation window "
                f"({c.settlement_ts}); it must never reach the gate population"
            )

    return GatePopulation(
        labeled=labeled,
        traded=traded,
        audit=audit,
        n_window_dropped=n_window_dropped,
        n_validation_window_seen=n_validation_window_seen,
    )
