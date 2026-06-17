"""Series-targeted full-history pull (the feasible path for the study sample).

The window-based historical pull is impractical: the historical market-listing
endpoint ignores the settled-ts filter and is a firehose of auto-generated
multivariate markets (null series_ticker). This script instead enumerates the
real series (GET /series, about 10,880 across all categories) and pulls each via
the working `series_ticker` filter, which is bounded per series and skips the
firehose. It writes one fingerprinted JSONL snapshot plus a manifest entry.

Throttled (a per-request delay) to leave rate-limit headroom for the live bot
that shares the API key. Read-only: GET market data only.

Run with the study venv python, ideally in the background:
  python scripts/pull_by_series.py --min-settled 2023-01-01 --max-settled 2026-05-31
Optional: --categories Politics Economics Sports (default: all categories).
"""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT / "src"))

from kalshi_flb.credentials import make_client  # noqa: E402
from kalshi_flb.ingest import ingest_by_series  # noqa: E402


def _date_to_ts(date_str: str) -> int:
    return int(datetime.fromisoformat(date_str).replace(tzinfo=UTC).timestamp())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Series-targeted Kalshi market pull.")
    parser.add_argument("--min-settled", default="2023-01-01")
    parser.add_argument("--max-settled", default="2026-05-31")
    parser.add_argument("--categories", nargs="*", default=None, help="include only these")
    parser.add_argument("--exclude-categories", nargs="*", default=None,
                        help="skip these (e.g. Crypto Financials, the high-frequency firehose)")
    parser.add_argument("--max-pages-per-series", type=int, default=40,
                        help="page cap per endpoint per series (bounds high-frequency series)")
    parser.add_argument("--request-delay", type=float, default=0.15,
                        help="seconds between requests (rate-limit politeness)")
    parser.add_argument("--out-dir", default=str(_ROOT / "data" / "snapshots"))
    parser.add_argument("--manifest", default=str(_ROOT / "data" / "manifest.toml"))
    args = parser.parse_args(argv)

    now = datetime.now(UTC)
    pulled_at = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    snapshot_id = "series-" + now.strftime("%Y%m%dT%H%M%SZ")

    client = make_client(request_delay=args.request_delay)
    try:
        all_series = client._get("/series").get("series", [])
        wanted = set(args.categories) if args.categories else None
        excluded = set(args.exclude_categories) if args.exclude_categories else set()
        tickers = [
            str(s["ticker"])
            for s in all_series
            if "ticker" in s
            and (wanted is None or s.get("category") in wanted)
            and s.get("category") not in excluded
        ]
        print(f"enumerated {len(all_series)} series; pulling {len(tickers)} "
              f"(include={'all' if wanted is None else sorted(wanted)}, "
              f"exclude={sorted(excluded)})", flush=True)
        result = ingest_by_series(
            client,
            series_tickers=tickers,
            min_settled_ts=_date_to_ts(args.min_settled),
            max_settled_ts=_date_to_ts(args.max_settled),
            out_dir=Path(args.out_dir),
            snapshot_id=snapshot_id,
            pulled_at=pulled_at,
            manifest_path=Path(args.manifest),
            max_pages_per_endpoint=args.max_pages_per_series,
        )
    finally:
        client.close()

    a = result.audit
    print(f"DONE snapshot {result.snapshot_id}: {result.markets_pulled} markets "
          f"from {result.series_count} series "
          f"({result.capped_series} page-capped, {result.series_failed} failed, "
          f"malformed={result.malformed})")
    print(f"  sha256 {result.sha256}")
    print(f"  labeled={a.labeled} traded={a.traded} never_traded={a.never_traded} "
          f"void={a.void} scalar={a.scalar} not_finalized={a.not_finalized} "
          f"unknown={a.unknown} missing_timeline={a.missing_timeline}")
    print(f"  written to {Path(args.out_dir) / result.relpath}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
