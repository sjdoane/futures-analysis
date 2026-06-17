"""Pull 1-hour candlesticks for the gate-window traded subset (Phase 2b).

The markets snapshot carries no candlesticks, but the pre-registered entry price
is `price_as_of(t)` read from candlesticks (PRE_REGISTRATION.md section 2), so
the gate-window traded markets need their candle history. This script streams a
series-targeted markets snapshot, selects the finalized YES/NO markets that
settle in the gate window and traded (volume > 0), and pulls each market's
1-hour candlesticks from the HISTORICAL endpoint (the gate window predates the
`GET /historical/cutoff`, so the per-ticker historical path is the only source;
it needs the ticker, not the series).

The raw candle payloads are stored verbatim (one JSONL line per market) so the
parse/attach layer owns the interpretation; this script does no lookahead-bearing
transformation, it only acquires. It is RESUMABLE (markets already in the output
are skipped) and THROTTLED (a per-request delay leaves rate headroom for the live
bot that shares the key). Read-only: it never places an order or touches a
portfolio endpoint.

Run with the study venv python, in the background:
  python scripts/pull_candlesticks.py
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from datetime import UTC, datetime
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT / "src"))

from kalshi_flb.credentials import make_client  # noqa: E402

GATE_LO = datetime(2023, 1, 1, tzinfo=UTC).timestamp()
GATE_HI = datetime(2025, 1, 1, tzinfo=UTC).timestamp()  # exclusive (through 2024)
# The historical-cutoff: markets settling before this use the per-ticker
# historical candlestick path. The default window (and the 2025 capacity-probe
# sample) is entirely pre-cutoff, so this script always uses historical routing.
_HISTORICAL_CUTOFF = datetime(2026, 4, 17, tzinfo=UTC).timestamp()
_DEFAULT_SNAP = _ROOT / "data" / "snapshots" / "series-20260616T042821Z" / "markets.jsonl"


def _ts(value: object) -> float | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.timestamp()


def window_traded(snapshot: Path, min_ts: float, max_ts: float) -> list[dict[str, object]]:
    """Stream the snapshot and select traded markets settling in [min_ts, max_ts).

    Returns a list of {ticker, open_ts, close_ts, settlement_ts, result} for
    finalized YES/NO markets with positive volume. Streamed line by line so the
    3.6 GB snapshot is never held in memory. The default window is the gate
    window; a later window (the 2025 capacity-probe sample) is also pre-cutoff,
    so the historical candlestick routing applies throughout.
    """
    out: list[dict[str, object]] = []
    with snapshot.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                m = json.loads(line)
            except json.JSONDecodeError:
                continue
            if m.get("status") != "finalized" or m.get("result") not in ("yes", "no"):
                continue
            settle = _ts(m.get("settlement_ts"))
            if settle is None or not (min_ts <= settle < max_ts):
                continue
            vol = m.get("volume_fp")
            if not vol or str(vol) in ("0", "0.0", ""):
                continue
            close = _ts(m.get("close_time"))
            open_ = _ts(m.get("open_time"))
            ticker = m.get("ticker")
            if not ticker or close is None:
                continue
            out.append(
                {
                    "ticker": str(ticker),
                    "open_ts": open_,
                    "close_ts": close,
                    "settlement_ts": m.get("settlement_ts"),
                    "result": m.get("result"),
                }
            )
    return out


def already_pulled(out_path: Path) -> set[str]:
    """Tickers already present in the output file (for resume)."""
    done: set[str] = set()
    if not out_path.exists():
        return done
    with out_path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            t = rec.get("ticker")
            if t:
                done.add(str(t))
    return done


def _date_to_ts(date_str: str) -> float:
    return datetime.fromisoformat(date_str).replace(tzinfo=UTC).timestamp()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Windowed candlestick pull (historical).")
    parser.add_argument("--snapshot", default=str(_DEFAULT_SNAP))
    parser.add_argument("--out", default=str(_ROOT / "data" / "candles" / "gate.jsonl"))
    parser.add_argument("--min-settled", default="2023-01-01", help="window start (inclusive)")
    parser.add_argument("--max-settled", default="2025-01-01", help="window end (exclusive)")
    parser.add_argument("--sample", type=int, default=None, help="random sample size (default all)")
    parser.add_argument("--seed", type=int, default=0, help="sample seed (reproducible)")
    parser.add_argument("--request-delay", type=float, default=0.15)
    parser.add_argument("--period-interval", type=int, default=60, help="candle minutes")
    parser.add_argument("--limit", type=int, default=None, help="cap markets (testing)")
    parser.add_argument("--log-every", type=int, default=250)
    args = parser.parse_args(argv)

    snapshot = Path(args.snapshot)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    min_ts = _date_to_ts(args.min_settled)
    max_ts = _date_to_ts(args.max_settled)
    if max_ts > _HISTORICAL_CUTOFF:
        print(
            f"WARNING: max-settled {args.max_settled} is past the historical cutoff "
            f"(2026-04-17); markets after it need live routing this script does not do",
            flush=True,
        )
    markets = window_traded(snapshot, min_ts, max_ts)
    if args.sample is not None and args.sample < len(markets):
        markets = random.Random(args.seed).sample(markets, args.sample)
    done = already_pulled(out_path)
    todo = [m for m in markets if m["ticker"] not in done]
    if args.limit is not None:
        todo = todo[: args.limit]
    print(
        f"window [{args.min_settled},{args.max_settled}) traded selected: {len(markets)}"
        f"{' (sampled)' if args.sample else ''}; already pulled: {len(done)}; "
        f"to pull: {len(todo)} (period={args.period_interval}m, delay={args.request_delay}s)",
        flush=True,
    )

    client = make_client(request_delay=args.request_delay)
    pulled = 0
    failed = 0
    empty = 0
    try:
        with out_path.open("a", encoding="utf-8") as fh:
            for i, m in enumerate(todo, 1):
                ticker = str(m["ticker"])
                if m["open_ts"] is not None:
                    start = int(m["open_ts"])
                else:
                    start = int(m["close_ts"]) - 60 * 86400
                end = int(m["close_ts"]) + 3600
                try:
                    resp = client.get_candlesticks(
                        "", ticker, start, end,
                        period_interval=args.period_interval, historical=True,
                    )
                    candles = resp.get("candlesticks") or resp.get("candles") or []
                except Exception as exc:  # noqa: BLE001 - one bad ticker must not abort the pull
                    failed += 1
                    fh.write(json.dumps({"ticker": ticker, "error": str(exc)[:200]}) + "\n")
                    fh.flush()
                    continue
                if not candles:
                    empty += 1
                rec = {
                    "ticker": ticker,
                    "open_ts": m["open_ts"],
                    "close_ts": m["close_ts"],
                    "settlement_ts": m["settlement_ts"],
                    "result": m["result"],
                    "n_candles": len(candles),
                    "candles": candles,
                }
                fh.write(json.dumps(rec, separators=(",", ":")) + "\n")
                fh.flush()
                pulled += 1
                if i % args.log_every == 0:
                    print(
                        f"  ...{i}/{len(todo)} pulled={pulled} failed={failed} empty={empty}",
                        flush=True,
                    )
    finally:
        client.close()

    print(f"DONE pulled={pulled} failed={failed} empty={empty} -> {out_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
