"""Tests for the gate-window loader and its structural window guard."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from kalshi_flb.analysis.load import (
    GATE_WINDOW,
    VALIDATION_WINDOW,
    GatePopulation,
    GateWindowViolation,
    WindowBounds,
    load_gate_population,
)


def _row(ticker: str, result: str, settle: str, close: str, vol: str, event: str) -> dict:
    return {
        "ticker": ticker,
        "event_ticker": event,
        "market_type": "binary",
        "status": "finalized",
        "result": result,
        "open_time": "2022-01-01T00:00:00Z",
        "close_time": close,
        "settlement_ts": settle,
        "volume_fp": vol,
    }


def _write(tmp_path: Path, rows: list[dict]) -> Path:
    p = tmp_path / "markets.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return p


# Rows straddling the gate/validation boundary. Hand-counted expectation:
#  gate-window kept = 3 (r1 yes traded, r2 no never-traded, r7 void)
#  validation-window seen = 2 (r3, r4)
#  window-dropped = 2 (r5 pre-2022, r6 no settlement time)
_ROWS = [
    _row("GATE-YES", "yes", "2024-06-15T12:00:00Z", "2024-06-14T12:00:00Z", "100", "E1"),
    _row("GATE-NO-NOVOL", "no", "2024-03-01T12:00:00Z", "2024-02-28T12:00:00Z", "0", "E2"),
    _row("VAL-2025", "yes", "2025-02-01T12:00:00Z", "2025-01-31T12:00:00Z", "50", "E3"),
    _row("VAL-2026", "no", "2026-03-01T12:00:00Z", "2026-02-28T12:00:00Z", "50", "E4"),
    _row("PRE-2022", "yes", "2022-12-01T12:00:00Z", "2022-11-30T12:00:00Z", "50", "E5"),
    _row("NO-SETTLE", "yes", "", "2024-05-01T12:00:00Z", "50", "E6"),
    _row("GATE-VOID", "", "2024-08-01T12:00:00Z", "2024-07-31T12:00:00Z", "10", "E7"),
]


def test_load_keeps_only_gate_window(tmp_path: Path) -> None:
    pop = load_gate_population(_write(tmp_path, _ROWS))
    assert isinstance(pop, GatePopulation)
    assert {c.ticker for c in pop.labeled} == {"GATE-YES", "GATE-NO-NOVOL"}
    assert {c.ticker for c in pop.traded} == {"GATE-YES"}
    assert pop.n_validation_window_seen == 2
    assert pop.n_window_dropped == 2


def test_load_audit_reconciles(tmp_path: Path) -> None:
    pop = load_gate_population(_write(tmp_path, _ROWS))
    a = pop.audit
    assert a.total == 3  # r1, r2, r7 reached partition
    assert a.labeled == 2
    assert a.traded == 1
    assert a.never_traded == 1
    assert a.void == 1
    a.check_invariant()  # buckets partition the input


def test_load_max_settlement_within_gate(tmp_path: Path) -> None:
    pop = load_gate_population(_write(tmp_path, _ROWS))
    assert pop.max_settlement_epoch <= GATE_WINDOW.max_ts


def test_load_raises_on_validation_leak(tmp_path: Path) -> None:
    # Force a 2025 row into the kept set by passing a window that overlaps the
    # validation span; the leak assertion (which always uses the real
    # VALIDATION_WINDOW) must fire.
    leaky_window = WindowBounds(min_ts=GATE_WINDOW.min_ts, max_ts=VALIDATION_WINDOW.max_ts)
    with pytest.raises(GateWindowViolation):
        load_gate_population(_write(tmp_path, _ROWS), window=leaky_window)


def test_load_empty_snapshot(tmp_path: Path) -> None:
    p = tmp_path / "empty.jsonl"
    p.write_text("", encoding="utf-8")
    pop = load_gate_population(p)
    assert pop.labeled == [] and pop.traded == []
    assert pop.n_window_dropped == 0 and pop.n_validation_window_seen == 0
