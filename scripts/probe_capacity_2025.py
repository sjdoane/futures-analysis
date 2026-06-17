"""Outcome-blind capacity probe: is the gate's capacity kill regime-specific?

The Phase 2 kill gate fired on criterion 3 (capacity): on the 2023-2024 gate
window the favorite-maker FLB edge is real and net-positive but the median
market absorbs only about 6 contracts, far below the 200-contract minimum. The
binding constraint is capacity, which is exactly the dimension that differs most
between the thin early-Kalshi gate window and the deeper current market.

This script probes whether that capacity constraint also binds on the
2025-2026 markets WITHOUT touching the reserved validation window's predictive
information. The discipline is strict: it measures ONLY market microstructure
(traded volume, the open/close span, the category), NEVER an outcome
(resolution, calibration, or strategy return). Market depth is a structural fact
knowable without any outcome, so measuring it does not consume the validation
reserve that Phase 4's walk-forward protects. It fits no strategy parameter and
reads no YES/NO label for inference (the finalized YES/NO filter is the same
survivorship gate used everywhere, not outcome-based inference).

It reuses the gate's capacity definition exactly: the volume-participation
ceiling is 0.10 * average daily volume, ADV = total traded volume / tradeable
days (floored at one day). Here the volume comes from the market row's `volume`
(the total), which sums the per-candle volumes the gate used, so the two are
comparable. The probe needs no candlestick pull.

CAVEAT: the markets snapshot excluded Crypto and Financials at pull, so this
probe covers every other 2025-2026 category (notably the high-volume Sports that
exploded post-2024) but not those two; a complete picture would re-pull them.
The depth is measured over all traded markets, not the favorite price band
(restricting to favorites would need a 2025-2026 candle pull), so it is a
market-structure comparison, not a favorite-band-exact one.

Run with the study venv python:
  python scripts/probe_capacity_2025.py
"""

from __future__ import annotations

import statistics
import sys
from collections import defaultdict
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT / "src"))

from kalshi_flb.analysis.enrich import enrich_contract, load_series_map  # noqa: E402
from kalshi_flb.analysis.load import (  # noqa: E402
    GATE_WINDOW,
    VALIDATION_WINDOW,
    iter_snapshot_rows,
)
from kalshi_flb.parse import parse_market  # noqa: E402

_SNAP = _ROOT / "data" / "snapshots" / "series-20260616T042821Z" / "markets.jsonl"
_SERIES_MAP = _ROOT / "results" / "series_category.json"
MIN_VIABLE = 200
PARTICIPATION = 0.10


def _ceiling(volume: float, open_epoch: float | None, close_epoch: float) -> float:
    days = 1.0
    if open_epoch is not None and close_epoch > open_epoch:
        days = max(1.0, (close_epoch - open_epoch) / 86400.0)
    adv = volume / days
    return PARTICIPATION * adv


def main() -> int:
    series_map = load_series_map(_SERIES_MAP)
    # ceilings[(window, category)] -> list of per-market ceilings
    ceilings: dict[tuple[str, str], list[float]] = defaultdict(list)
    by_year: dict[int, list[float]] = defaultdict(list)

    for row in iter_snapshot_rows(_SNAP):
        if row.get("status") != "finalized" or row.get("result") not in ("yes", "no"):
            continue
        try:
            c = parse_market(row)
        except (KeyError, ValueError):
            continue
        if c.settlement_ts is None or c.close_time is None:
            continue
        if c.volume is None or c.volume <= 0:
            continue  # traded only (the same survivorship gate; not outcome inference)
        settle_epoch = int(c.settlement_ts.timestamp())
        if GATE_WINDOW.contains(settle_epoch):
            window = "gate(2023-2024)"
        elif VALIDATION_WINDOW.contains(settle_epoch):
            window = "validation(2025-2026)"
        else:
            continue
        open_epoch = None if c.open_time is None else c.open_time.timestamp()
        ceil = _ceiling(float(c.volume), open_epoch, c.close_time.timestamp())
        category = enrich_contract(c, series_map).category.value
        ceilings[(window, category)].append(ceil)
        if window.startswith("validation"):
            by_year[c.settlement_ts.year].append(ceil)

    def summarize(vals: list[float]) -> str:
        if not vals:
            return "n=0"
        vals_sorted = sorted(vals)
        med = statistics.median(vals_sorted)
        p90 = vals_sorted[min(len(vals_sorted) - 1, int(0.90 * len(vals_sorted)))]
        frac_ok = sum(1 for v in vals if v >= MIN_VIABLE) / len(vals)
        return (f"n={len(vals):6d}  median_ceiling={med:9.1f}  "
                f"p90={p90:11.1f}  frac>=200={frac_ok:6.3f}")

    print("Volume-participation capacity ceiling (0.10 * ADV), contracts per market.")
    print(f"Minimum-viable size = {MIN_VIABLE}. Outcome-blind microstructure only.\n")
    windows = ["gate(2023-2024)", "validation(2025-2026)"]
    categories = sorted({cat for (_w, cat) in ceilings})
    for window in windows:
        allvals: list[float] = []
        print(f"=== {window} ===")
        for cat in categories:
            vals = ceilings.get((window, cat), [])
            allvals.extend(vals)
            if vals:
                print(f"  {cat:14s} {summarize(vals)}")
        print(f"  {'(ALL)':14s} {summarize(allvals)}\n")
    print("=== validation by year ===")
    for year in sorted(by_year):
        print(f"  {year}: {summarize(by_year[year])}")
    print("\nNote: Crypto and Financials were excluded at pull and are absent here.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
