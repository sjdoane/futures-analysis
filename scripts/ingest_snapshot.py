"""Run a resolved-market ingest against the live Kalshi API.

Pulls settled markets over a window, writes a fingerprinted JSONL snapshot under
data/snapshots/, and appends the survivorship audit to data/manifest.toml.

Examples (run with the study venv python):
  # bounded smoke (recent window, post-cutoff so live-only, capped):
  python scripts/ingest_snapshot.py --min-settled 2026-06-01 \
      --max-settled 2026-06-12 --max-markets 2000
  # the full pre-registered window (long job; pre-cutoff uses /historical/*):
  python scripts/ingest_snapshot.py --min-settled 2023-01-01 --max-settled 2026-05-31

The pre-registered study window is settled_ts in [2023-01-01, 2026-05-31]
(PRE_REGISTRATION.md section 1). Candlesticks for the traded subset are pulled
in a later phase.
"""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT / "src"))

from kalshi_flb.credentials import make_client  # noqa: E402
from kalshi_flb.ingest import ingest_snapshot  # noqa: E402


def _date_to_ts(date_str: str) -> int:
    return int(datetime.fromisoformat(date_str).replace(tzinfo=UTC).timestamp())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ingest resolved Kalshi markets.")
    parser.add_argument("--min-settled", required=True, help="ISO date, inclusive")
    parser.add_argument("--max-settled", required=True, help="ISO date, inclusive")
    parser.add_argument("--max-markets", type=int, default=None, help="cap for a bounded run")
    parser.add_argument("--out-dir", default=str(_ROOT / "data" / "snapshots"))
    parser.add_argument("--manifest", default=str(_ROOT / "data" / "manifest.toml"))
    args = parser.parse_args(argv)

    now = datetime.now(UTC)
    pulled_at = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    snapshot_id = "snap-" + now.strftime("%Y%m%dT%H%M%SZ")

    client = make_client()
    try:
        result = ingest_snapshot(
            client,
            min_settled_ts=_date_to_ts(args.min_settled),
            max_settled_ts=_date_to_ts(args.max_settled),
            out_dir=Path(args.out_dir),
            snapshot_id=snapshot_id,
            pulled_at=pulled_at,
            manifest_path=Path(args.manifest),
            max_markets=args.max_markets,
        )
    finally:
        client.close()

    a = result.audit
    print(f"snapshot {result.snapshot_id}: {result.markets_pulled} markets pulled "
          f"(partial={result.partial}, malformed={result.malformed})")
    print(f"  sha256 {result.sha256}")
    for s in result.segments:
        kind = "historical" if s.historical else "live"
        print(f"  segment[{kind}] pages={s.pages} pulled={s.pulled} "
              f"capped={s.capped} skipped={s.skipped}")
    print(f"  labeled={a.labeled} traded={a.traded} never_traded={a.never_traded} "
          f"void={a.void} scalar={a.scalar} not_finalized={a.not_finalized} "
          f"unknown={a.unknown} missing_timeline={a.missing_timeline}")
    print(f"  written to {Path(args.out_dir) / result.relpath}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
