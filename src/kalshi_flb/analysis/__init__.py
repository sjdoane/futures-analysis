"""Phase 2b: the FLB gate consume side.

Turns the committed markets snapshot and the gate-window candlestick pull into
the calibration panel, the FLB surface, and the three frozen kill-gate criteria.
This package CONSUMES the data layer (records, survivorship, parse, fees) and the
Phase 2a calibration package; it owns no data acquisition (the candlestick pull
is a separate script).

Dependency order: load -> enrich -> candles -> panel -> cost -> capacity ->
flb_surface -> kill_gate, orchestrated by scripts/run_gate.py. The gate is
computed on the gate window only (2023-2024); the validation window (2025 to
2026-05-31) is structurally fenced off (see load.WindowBounds).
"""

from __future__ import annotations

from kalshi_flb.analysis.load import (
    GATE_WINDOW,
    VALIDATION_WINDOW,
    GatePopulation,
    GateWindowViolation,
    WindowBounds,
    iter_snapshot_rows,
    load_gate_population,
)

__all__ = [
    "GATE_WINDOW",
    "VALIDATION_WINDOW",
    "GatePopulation",
    "GateWindowViolation",
    "WindowBounds",
    "iter_snapshot_rows",
    "load_gate_population",
]
