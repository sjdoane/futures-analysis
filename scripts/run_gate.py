"""Run the Phase 2b kill gate and write the committed artifact (Module 6 CLI).

A thin command-line wrapper over `kalshi_flb.analysis.gate_run`. Loads the
gate-window population, attaches the on-disk candles, evaluates the three
kill-gate criteria, prints a human verdict, and writes
`results/gate/<snapshot_id>.json`. It NEVER pulls from the network (the candle
pull is a separate, already-run script).

Run with the study venv python:
  python scripts/run_gate.py
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT / "src"))

from kalshi_flb.analysis.gate_run import (  # noqa: E402
    GATE_CAVEATS,
    assemble,
    build_artifact,
    snapshot_id,
)
from kalshi_flb.analysis.kill_gate import evaluate_gate  # noqa: E402

_DEFAULT_SNAP = _ROOT / "data" / "snapshots" / "series-20260616T042821Z" / "markets.jsonl"
_DEFAULT_CANDLES = _ROOT / "data" / "candles" / "gate.jsonl"
_DEFAULT_SERIES_MAP = _ROOT / "results" / "series_category.json"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the Phase 2b kill gate.")
    parser.add_argument("--snapshot", default=str(_DEFAULT_SNAP))
    parser.add_argument("--candles", default=str(_DEFAULT_CANDLES))
    parser.add_argument("--series-map", default=str(_DEFAULT_SERIES_MAP))
    parser.add_argument("--manifest", default=str(_ROOT / "data" / "manifest.toml"))
    parser.add_argument("--out-dir", default=str(_ROOT / "results" / "gate"))
    parser.add_argument("--bootstrap", type=int, default=10000)
    args = parser.parse_args(argv)

    snapshot_jsonl = Path(args.snapshot)
    bundle = assemble(snapshot_jsonl, Path(args.candles), Path(args.series_map))
    verdict = evaluate_gate(
        bundle["costed_by_lead"], bundle["caps_by_ticker"],
        n_bootstrap=args.bootstrap, caveats=GATE_CAVEATS,
    )
    artifact = build_artifact(
        verdict, bundle, snapshot_jsonl=snapshot_jsonl,
        series_map_path=Path(args.series_map), manifest=Path(args.manifest),
    )

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{snapshot_id(snapshot_jsonl)}.json"
    out_path.write_text(json.dumps(artifact, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    h = verdict.headline
    print(f"GATE VERDICT: {verdict.overall}")
    print(f"  headline (pooled H3, threshold {h.threshold}): "
          f"{h.n_favorite_obs} obs / {h.n_favorite_events} events; "
          f"underpowered={h.underpowered} kill={h.kill} survives={h.survives}")
    if h.criterion1 is not None:
        print(f"  C1 net mean={h.criterion1.net_mean:.4f} "
              f"lower_bound={h.criterion1.lower_bound_robust:.4f} kill={h.criterion1.kill}")
    if h.criterion2 is not None:
        c2 = h.criterion2
        print(f"  C2 kill={c2.kill} (slope_neg={c2.slope_negative} "
              f"sig={c2.significant} projects<=0={c2.projects_nonpositive_2yr})")
    if h.criterion3 is not None:
        print(f"  C3 median ceiling={h.criterion3.median_ceiling:.0f} kill={h.criterion3.kill}")
    for reason in verdict.kill_reasons:
        print(f"  reason: {reason}")
    print(f"  powered cells: killed={verdict.n_cells_killed} survived={verdict.n_cells_survived}")
    print(f"  wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
