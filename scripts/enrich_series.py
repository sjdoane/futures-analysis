"""Pull the series-to-category map and commit it for offline reproducibility.

One read-only `GET /series` (cursor-paged defensively, though the endpoint has
returned the full set in a single page) builds `{series_ticker: {category}}` and
writes `results/series_category.json`. The gate consumes this committed map, so a
gate run reproduces offline without re-hitting the API. Read-only: it never
places an order or touches a portfolio endpoint.

Run with the study venv python:
  python scripts/enrich_series.py
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT / "src"))

from kalshi_flb.credentials import make_client  # noqa: E402


def fetch_series(client: Any) -> dict[str, dict[str, str]]:
    """Return {series_ticker: {"category": <raw category>, "title": <title>}}.

    Pages on the `cursor` field if the endpoint ever returns one (it has not so
    far). A series with no ticker is skipped.
    """
    out: dict[str, dict[str, str]] = {}
    cursor: str | None = None
    seen_cursors: set[str] = set()
    while True:
        params = {"cursor": cursor} if cursor else None
        payload = client._get("/series", params)
        for s in payload.get("series", []):
            ticker = s.get("ticker")
            if not ticker:
                continue
            out[str(ticker)] = {
                "category": str(s.get("category", "")),
                "title": str(s.get("title", "")),
            }
        cursor = payload.get("cursor") or None
        if not cursor or cursor in seen_cursors:
            break
        seen_cursors.add(cursor)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Pull series -> category map.")
    parser.add_argument("--out", default=str(_ROOT / "results" / "series_category.json"))
    args = parser.parse_args(argv)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    client = make_client(request_delay=0.0)
    try:
        series_map = fetch_series(client)
    finally:
        client.close()

    # Sorted keys for a deterministic, diff-friendly committed artifact.
    out_path.write_text(
        json.dumps(series_map, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    categories = sorted({v["category"] for v in series_map.values() if v["category"]})
    print(f"wrote {len(series_map)} series to {out_path}")
    print(f"raw categories: {categories}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
