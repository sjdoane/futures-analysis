"""Favorite-band capacity on the 2025 sample (outcome-blind).

The overall 2025-2026 market is 2-3x deeper than the gate window, but the gate's
capacity kill was on the FAVORITE price band specifically (price >= 0.85 at the
entry lead), which is about 4x thinner than the overall market. This script
measures the EXACT favorite-band capacity on a random sample of 2025 markets,
using a candlestick pull, so the comparison to the gate window's favorite-band
median (about 6 contracts) is apples to apples.

Discipline (strict): this is OUTCOME-BLIND. It uses the entry quote
(price_as_of, a microstructure quantity) to identify favorites and the traded
volume to size capacity. It NEVER reads the resolution (the `result` field is
deliberately not consulted), computes no calibration, and fits no strategy
parameter. Identifying which markets had a favorite quote and how deep they were
is a structural fact knowable without any outcome, so it does not consume the
reserved validation window's predictive information (which Phase 4's walk-forward
protects).

Consumes the sample candle store written by
`scripts/pull_candlesticks.py --min-settled 2025-01-01 --max-settled 2026-01-01
--sample 20000`. Run with the study venv python:
  python scripts/probe_favorite_capacity.py
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT / "src"))

from kalshi_flb.analysis.candles import parse_candle_row  # noqa: E402

PRIMARY_LEAD = timedelta(days=3)  # H3, the gate's primary lead
THRESHOLD = 0.85                  # favorites at or above (PRE_REGISTRATION section 5)
PARTICIPATION = 0.10
MIN_VIABLE = 200
GATE_FAVORITE_MEDIAN = 6.3        # the gate-window favorite-band median ceiling


def _favorite_ceiling(rec: dict) -> tuple[float, float] | None:
    """Return (favorite_price, capacity_ceiling) if the market was a favorite at
    the entry lead, else None. Outcome-blind: reads only the quote and volume."""
    raw = rec.get("candles") or []
    if not raw:
        return None
    parsed = []
    for c in raw:
        if not isinstance(c, dict):
            continue
        try:
            parsed.append(parse_candle_row(c))
        except (KeyError, ValueError, TypeError, OverflowError):
            continue
    if not parsed:
        return None
    close_ts = rec.get("close_ts")
    if close_ts is None:
        return None
    close = datetime.fromtimestamp(float(close_ts), UTC)
    t = close - PRIMARY_LEAD

    # price_as_of(t): the largest-ts <= t two-sided mid (the entry quote).
    price = None
    best_ts = None
    for candle, _stat in parsed:
        if candle.ts > t:
            continue
        mid = candle.two_sided_mid()
        if mid is None:
            continue
        if best_ts is None or candle.ts >= best_ts:
            best_ts = candle.ts
            price = mid
    if price is None or float(price) < THRESHOLD:
        return None  # not fillable, or not a favorite at the entry lead

    # Capacity: total traded volume up to close / tradeable days (the gate's ADV).
    total_vol = sum(
        float(stat.volume) for candle, stat in parsed
        if stat.volume is not None and candle.ts <= close
    )
    open_ts = rec.get("open_ts")
    days = 1.0
    if open_ts is not None and float(close_ts) > float(open_ts):
        days = max(1.0, (float(close_ts) - float(open_ts)) / 86400.0)
    ceiling = PARTICIPATION * total_vol / days
    return float(price), ceiling


def _summary(label: str, vals: list[float]) -> None:
    if not vals:
        print(f"  {label}: n=0")
        return
    s = sorted(vals)
    n = len(s)
    def q(p: float) -> float:
        return s[min(n - 1, int(p * n))]
    frac200 = sum(1 for v in vals if v >= MIN_VIABLE) / n
    frac50 = sum(1 for v in vals if v >= 50) / n
    print(f"  {label}: n={n} median={statistics.median(s):.1f} "
          f"p25={q(0.25):.1f} p75={q(0.75):.1f} p90={q(0.90):.1f} "
          f"frac>=50={frac50:.3f} frac>=200={frac200:.3f}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Favorite-band capacity probe (2025).")
    default_candles = _ROOT / "data" / "candles" / "fav_probe_2025.jsonl"
    parser.add_argument("--candles", default=str(default_candles))
    args = parser.parse_args(argv)

    n_total = 0
    n_with_candles = 0
    ceilings: list[float] = []
    prices: list[float] = []
    with Path(args.candles).open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if "error" in rec:
                continue
            n_total += 1
            if rec.get("candles"):
                n_with_candles += 1
            res = _favorite_ceiling(rec)
            if res is not None:
                price, ceiling = res
                prices.append(price)
                ceilings.append(ceiling)

    fav_rate = len(ceilings) / n_with_candles if n_with_candles else 0.0
    print("Favorite-band (price >= 0.85 at the 3-day lead) capacity, 2025 sample.")
    print("Outcome-blind: entry quote + volume only, no resolution consulted.\n")
    print(f"sample markets: {n_total} ; with candles: {n_with_candles} ; "
          f"favorites at H3: {len(ceilings)} (favorite rate {fav_rate:.3f})")
    if prices:
        print(f"favorite entry price: median {statistics.median(prices):.3f}")
    print()
    print("Capacity ceiling (0.10 * ADV), contracts per favorite market:")
    _summary("2025 favorite band", ceilings)
    print(f"\n  gate-window (2023-2024) favorite-band median was ~{GATE_FAVORITE_MEDIAN} "
          f"contracts (kill: < {MIN_VIABLE}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
