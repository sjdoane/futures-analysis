"""Regenerate the report figures from the committed data and the gate pipeline.

Produces the three report figures as committed PNGs under docs/figures/:
  1. fig1_calibration.png   the reliability diagram / FLB shape (observed YES
     frequency versus price, with event-clustered Wilson error bars and the
     45-degree perfect-calibration line).
  2. fig2_capacity.png      the per-market capacity ceiling distribution, gate
     window versus the 2025 favorite sample, with the 200-contract line.
  3. fig3_category.png      the net-of-cost favorite edge by category with its
     one-sided 95 percent lower bound.

It re-runs the gate assembly (the snapshot stream plus the gate candle store) so
the figures trace to the same data the verdict did. matplotlib is the only extra
dependency and is render-only. Run with the study venv python:
  python scripts/figures.py
"""

from __future__ import annotations

import json
import statistics
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT / "src"))

from kalshi_flb.analysis.candles import parse_candle_row  # noqa: E402
from kalshi_flb.analysis.gate_run import PRIMARY_LEAD_SECONDS, assemble  # noqa: E402
from kalshi_flb.calibration.binning import BinScheme  # noqa: E402
from kalshi_flb.calibration.reliability import compute_reliability  # noqa: E402

_SNAP = _ROOT / "data" / "snapshots" / "series-20260616T042821Z" / "markets.jsonl"
_GATE = _ROOT / "data" / "candles" / "gate.jsonl"
_FAV2025 = _ROOT / "data" / "candles" / "fav_probe_2025.jsonl"
_SERIES_MAP = _ROOT / "results" / "series_category.json"
_ARTIFACT = _ROOT / "results" / "gate" / "series-20260616T042821Z.json"
_OUT = _ROOT / "docs" / "figures"
_INK = "#1b3a4b"
_ACCENT = "#c1666b"


def fig1_calibration(rows: list) -> None:
    p = [r.price for r in rows]
    y = [r.label for r in rows]
    ev = [r.event_ticker for r in rows]
    diag = compute_reliability(p, y, ev, n_bins=20, scheme=BinScheme.EQUAL_WIDTH)
    xs = [b.mean_p for b in diag.bins]
    obs = [b.observed_freq for b in diag.bins]
    lo = [b.observed_freq - b.wilson_lo for b in diag.bins]
    hi = [b.wilson_hi - b.observed_freq for b in diag.bins]

    fig, ax = plt.subplots(figsize=(6.4, 6.0))
    ax.plot([0, 1], [0, 1], color="#888", lw=1, ls="--", label="perfect calibration")
    ax.errorbar(xs, obs, yerr=[lo, hi], fmt="o", color=_INK, ms=4, lw=1,
                capsize=2, label="observed (clustered Wilson 95%)")
    ax.axvspan(0.85, 1.0, color=_ACCENT, alpha=0.08)
    ax.text(0.86, 0.06, "favorite band\n(>= 0.85)", color=_ACCENT, fontsize=8)
    ax.set_xlabel("price (implied probability) at the 3-day entry lead")
    ax.set_ylabel("realized YES frequency")
    ax.set_title("Kalshi calibration and the favorite-longshot bias\n"
                 f"gate window 2023-2024, fillable universe (n={diag.n_obs})",
                 fontsize=10)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.legend(loc="upper left", fontsize=8)
    ax.grid(True, alpha=0.2)
    fig.tight_layout()
    fig.savefig(_OUT / "fig1_calibration.png", dpi=150)
    plt.close(fig)


def _fav_ceilings_2025() -> list[float]:
    out: list[float] = []
    if not _FAV2025.exists():
        return out
    with _FAV2025.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if "error" in rec or not rec.get("candles"):
                continue
            parsed = []
            for c in rec["candles"]:
                if isinstance(c, dict):
                    try:
                        parsed.append(parse_candle_row(c))
                    except (KeyError, ValueError, TypeError, OverflowError):
                        continue
            close_ts = rec.get("close_ts")
            if not parsed or close_ts is None:
                continue
            close = datetime.fromtimestamp(float(close_ts), UTC)
            t = close - timedelta(days=3)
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
            if price is None or float(price) < 0.85:
                continue
            total_vol = sum(float(s.volume) for cd, s in parsed
                            if s.volume is not None and cd.ts <= close)
            open_ts = rec.get("open_ts")
            days = 1.0
            if open_ts is not None and float(close_ts) > float(open_ts):
                days = max(1.0, (float(close_ts) - float(open_ts)) / 86400.0)
            out.append(0.10 * total_vol / days)
    return out


def fig2_capacity(gate_fav_ceilings: list[float]) -> None:
    val = _fav_ceilings_2025()
    import numpy as np
    bins = np.logspace(-1, 4, 40)
    fig, ax = plt.subplots(figsize=(7.0, 4.6))
    if gate_fav_ceilings:
        gmed = statistics.median(gate_fav_ceilings)
        ax.hist(gate_fav_ceilings, bins=bins, alpha=0.55, color=_INK,
                label=f"gate 2023-2024 favorites (median {gmed:.0f})")
    if val:
        ax.hist(val, bins=bins, alpha=0.55, color=_ACCENT,
                label=f"2025 favorites (median {statistics.median(val):.0f})")
    ax.axvline(200, color="black", lw=1.2, ls="--", label="200-contract minimum")
    ax.set_xscale("log")
    ax.set_xlabel("per-market capacity ceiling (0.10 * ADV), contracts (log scale)")
    ax.set_ylabel("favorite markets")
    ax.set_title("Capacity is the binding constraint, and it is improving\n"
                 "favorite-band (price >= 0.85) per-market ceiling", fontsize=10)
    ax.legend(loc="upper right", fontsize=8)
    ax.grid(True, alpha=0.2)
    fig.tight_layout()
    fig.savefig(_OUT / "fig2_capacity.png", dpi=150)
    plt.close(fig)


def fig3_category(artifact: dict) -> None:
    cells = [c for c in artifact["cells"]
             if c["group"] is not None and c["criterion1"] is not None]
    cells.sort(key=lambda c: c["criterion1"]["net_mean"])
    names = [c["group"] for c in cells]
    means = [c["criterion1"]["net_mean"] for c in cells]
    lbs = [c["criterion1"]["lower_bound_robust"] for c in cells]
    errs = [m - lb for m, lb in zip(means, lbs, strict=True)]

    fig, ax = plt.subplots(figsize=(6.8, 4.2))
    ax.axhline(0, color="black", lw=1)
    ax.bar(names, means, yerr=[errs, [0] * len(errs)], color=_INK, alpha=0.85,
           capsize=3, error_kw={"ecolor": _ACCENT})
    ax.set_ylabel("net-of-cost favorite edge\n(per dollar; bar=mean, whisker=95% lower bound)")
    ax.set_title("The edge is real and positive across categories\n"
                 "favorites >= 0.85, maker fill, gate window", fontsize=10)
    ax.grid(True, axis="y", alpha=0.2)
    fig.tight_layout()
    fig.savefig(_OUT / "fig3_category.png", dpi=150)
    plt.close(fig)


def main() -> int:
    _OUT.mkdir(parents=True, exist_ok=True)
    print("assembling the gate pipeline (streaming the snapshot)...", flush=True)
    bundle = assemble(_SNAP, _GATE, _SERIES_MAP)
    rows = bundle["rows_by_lead"].get(PRIMARY_LEAD_SECONDS, [])
    caps = bundle["caps_by_ticker"]
    # gate favorite-band tickers (price >= 0.85 at H3) -> their ceilings
    fav_tickers = {r.ticker for r in rows if r.price >= 0.85}
    gate_fav_ceilings = [caps[t].ceiling for t in fav_tickers if t in caps]

    artifact = json.loads(_ARTIFACT.read_text(encoding="utf-8"))
    print("rendering fig1 (calibration)...", flush=True)
    fig1_calibration(rows)
    print("rendering fig2 (capacity)...", flush=True)
    fig2_capacity(gate_fav_ceilings)
    print("rendering fig3 (category edge)...", flush=True)
    fig3_category(artifact)
    print(f"wrote 3 figures to {_OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
