"""End-to-end resolved-market ingest into a fingerprinted snapshot.

Orchestrates the already-tested primitives: read the historical cutoff, route
the settled-time window between the live and historical endpoints
(`plan_settled_routing`), page through the raw market payloads, filter each row
to the requested settled window CLIENT-SIDE, then parse and partition them for
the survivorship audit. The raw payloads are sorted by ticker and written as a
deterministic JSONL snapshot (so the SHA256 fingerprint depends on the SET of
markets, not the cursor arrival order), and recorded in the committed manifest
so a result traces to the exact data it was computed on. Candlesticks (the
`price_as_of` source) are pulled separately for the traded subset in a later
phase; this snapshot is the resolved-market metadata.

CLIENT-SIDE WINDOW FILTER (load-bearing, verified 2026-06-15): the live
`GET /markets` endpoint honors `min/max_settled_ts`, but `GET /historical/markets`
IGNORES them and returns markets in descending settled order from the cutoff.
So the window is enforced client-side on every row, and the historical segment
stops early once a full page falls entirely below the window (descending order).
This keeps the snapshot window-correct regardless of the endpoint, but a full
pre-cutoff pull of an OLD window is still inefficient (it scans back from the
cutoff); resolving the correct historical filter parameter is a Phase 2
prerequisite before the full study pull (see ROADMAP).

The pull is read-only. A `max_markets` cap bounds a run; the cap, per-segment
pull and filter counts, and a `partial` flag are recorded, so a bounded slice is
never mistaken for a census (METHODOLOGY 3.3).
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from .client import cutoff_date_to_ts, plan_settled_routing
from .parse import parse_market, parse_timestamp
from .survivorship import SurvivorshipAudit, partition


class MarketSource(Protocol):
    """The read-only client surface the ingest needs (lets tests inject a fake)."""

    def historical_cutoff(self) -> dict[str, Any]: ...

    def iter_pages(
        self,
        *,
        historical: bool = ...,
        status: str | None = ...,
        params: dict[str, Any] | None = ...,
        page_limit: int = ...,
    ) -> Iterator[dict[str, Any]]: ...


@dataclass(frozen=True)
class SegmentPull:
    """What one routing segment actually returned (or that it was skipped)."""

    historical: bool
    min_ts: int
    max_ts: int
    pages: int
    pulled: int
    filtered_out: int
    capped: bool
    skipped: bool


@dataclass(frozen=True)
class SnapshotResult:
    """The outcome of an ingest run, recorded in the manifest."""

    snapshot_id: str
    pulled_at: str
    min_settled_ts: int
    max_settled_ts: int
    historical_cutoff_ts: int
    markets_pulled: int
    malformed: int
    partial: bool
    segments: tuple[SegmentPull, ...]
    sha256: str
    relpath: str
    audit: SurvivorshipAudit


def _settled_epoch(market: dict[str, Any]) -> int | None:
    ts = parse_timestamp(market.get("settlement_ts"))
    return None if ts is None else int(ts.timestamp())


def pull_settled(
    client: MarketSource,
    min_settled_ts: int,
    max_settled_ts: int,
    max_markets: int | None = None,
) -> tuple[list[dict[str, Any]], int, tuple[SegmentPull, ...]]:
    """Pull raw settled-market payloads over a window, routed and window-filtered.

    Returns (rows, historical_cutoff_ts, segments). Every row is filtered
    CLIENT-SIDE to [min_settled_ts, max_settled_ts]. The cap is accounted PER
    SEGMENT: if it bites, that segment is marked `capped` and every later
    planned segment is recorded as `skipped`, so a capped straddling run cannot
    present as a full census. The historical segment stops early once a full
    page is entirely below the window (the endpoint returns descending order).
    """
    cutoff = client.historical_cutoff()
    cutoff_ts = cutoff_date_to_ts(str(cutoff["market_settled_ts"]))
    planned = plan_settled_routing(cutoff_ts, min_settled_ts, max_settled_ts)

    rows: list[dict[str, Any]] = []
    segments: list[SegmentPull] = []
    hit_cap = False
    for seg in planned:
        if hit_cap:
            segments.append(
                SegmentPull(seg.historical, seg.min_ts, seg.max_ts, 0, 0, 0, False, True)
            )
            continue
        params = {"min_settled_ts": seg.min_ts, "max_settled_ts": seg.max_ts}
        seg_rows = 0
        seg_pages = 0
        seg_filtered = 0
        seg_capped = False
        for page in client.iter_pages(
            historical=seg.historical, status="settled", params=params
        ):
            seg_pages += 1
            markets = page.get("markets", [])
            any_at_or_above_min = False
            for market in markets:
                epoch = _settled_epoch(market)
                if epoch is not None and epoch >= seg.min_ts:
                    any_at_or_above_min = True
                if epoch is None or not (seg.min_ts <= epoch <= seg.max_ts):
                    seg_filtered += 1
                    continue
                if max_markets is not None and len(rows) >= max_markets:
                    seg_capped = True
                    hit_cap = True
                    break
                rows.append(market)
                seg_rows += 1
            if seg_capped:
                break
            # descending early-stop: a full page below the window means the
            # historical endpoint has paged past it (it returns descending order).
            if seg.historical and markets and not any_at_or_above_min:
                break
        segments.append(
            SegmentPull(
                seg.historical, seg.min_ts, seg.max_ts,
                seg_pages, seg_rows, seg_filtered, seg_capped, False,
            )
        )
    return rows, cutoff_ts, tuple(segments)


def _sha256_jsonl(rows: list[dict[str, Any]]) -> tuple[bytes, str]:
    """Serialize rows to deterministic JSONL bytes (ticker-sorted) and hash them.

    Sorting by ticker makes the fingerprint depend on the SET of markets, not on
    the cursor arrival order (which the API does not guarantee to be stable).
    """
    ordered = sorted(rows, key=lambda r: str(r.get("ticker", "")))
    lines = [json.dumps(r, sort_keys=True, separators=(",", ":")) for r in ordered]
    payload = ("\n".join(lines) + "\n").encode("utf-8") if lines else b""
    return payload, hashlib.sha256(payload).hexdigest()


def _segments_toml(segments: tuple[SegmentPull, ...]) -> str:
    items = []
    for s in segments:
        items.append(
            "{"
            f"historical = {'true' if s.historical else 'false'}, "
            f"min_ts = {s.min_ts}, max_ts = {s.max_ts}, "
            f"pages = {s.pages}, pulled = {s.pulled}, filtered_out = {s.filtered_out}, "
            f"capped = {'true' if s.capped else 'false'}, "
            f"skipped = {'true' if s.skipped else 'false'}"
            "}"
        )
    return "[" + ", ".join(items) + "]"


def _manifest_block(result: SnapshotResult) -> str:
    a = result.audit
    return (
        "\n[[snapshot]]\n"
        f'id = "{result.snapshot_id}"\n'
        f'pulled_at = "{result.pulled_at}"\n'
        f"settled_window = [{result.min_settled_ts}, {result.max_settled_ts}]\n"
        f"historical_cutoff_ts = {result.historical_cutoff_ts}\n"
        f"markets_pulled = {result.markets_pulled}\n"
        f"malformed = {result.malformed}\n"
        f"partial = {'true' if result.partial else 'false'}\n"
        f"segments = {_segments_toml(result.segments)}\n"
        f'sha256 = "{result.sha256}"\n'
        f'relpath = "{result.relpath}"\n'
        f"# survivorship audit (the dropped-row provenance)\n"
        f"labeled = {a.labeled}\n"
        f"traded = {a.traded}\n"
        f"never_traded = {a.never_traded}\n"
        f"not_finalized = {a.not_finalized}\n"
        f"void = {a.void}\n"
        f"scalar = {a.scalar}\n"
        f"unknown = {a.unknown}\n"
        f"missing_timeline = {a.missing_timeline}\n"
    )


def ingest_snapshot(
    client: MarketSource,
    min_settled_ts: int,
    max_settled_ts: int,
    out_dir: Path,
    snapshot_id: str,
    pulled_at: str,
    manifest_path: Path,
    max_markets: int | None = None,
) -> SnapshotResult:
    """Run the ingest, write the snapshot and audit, append the manifest entry.

    `pulled_at` and `snapshot_id` are caller-supplied (the run script stamps the
    time) so this function is deterministic and testable. Per-row parsing is
    wrapped so one malformed row is counted, not fatal. The snapshot JSONL
    (ticker-sorted) and its SHA256 plus the survivorship audit and per-segment
    pull counts are appended to `manifest_path`.
    """
    rows, cutoff_ts, segments = pull_settled(
        client, min_settled_ts, max_settled_ts, max_markets
    )

    contracts = []
    malformed = 0
    for r in rows:
        try:
            contracts.append(parse_market(r))
        except (KeyError, ValueError):
            malformed += 1
    _, _, audit = partition(contracts)
    audit.check_invariant()

    payload, digest = _sha256_jsonl(rows)
    snap_dir = out_dir / snapshot_id
    snap_dir.mkdir(parents=True, exist_ok=True)
    (snap_dir / "markets.jsonl").write_bytes(payload)

    partial = any(s.capped or s.skipped for s in segments)
    result = SnapshotResult(
        snapshot_id=snapshot_id,
        pulled_at=pulled_at,
        min_settled_ts=min_settled_ts,
        max_settled_ts=max_settled_ts,
        historical_cutoff_ts=cutoff_ts,
        markets_pulled=len(rows),
        malformed=malformed,
        partial=partial,
        segments=segments,
        sha256=digest,
        relpath=f"{snapshot_id}/markets.jsonl",
        audit=audit,
    )
    # Single append write of the formatted block (small, append-only). The
    # manifest is single-user; concurrent runs are out of scope. The snapshot
    # bytes are written before the manifest entry, so a crash leaves a
    # detectable orphan snapshot rather than a corrupt manifest.
    with manifest_path.open("a", encoding="utf-8") as fh:
        fh.write(_manifest_block(result))
    return result


# --- Series-targeted ingest -------------------------------------------------
#
# The window-based pull above is impractical for the full pre-cutoff history:
# the historical market-listing endpoint ignores the window filter and is a
# firehose dominated by auto-generated multivariate markets (null series_ticker,
# verified 2026-06-15). The series-targeted pull below enumerates the real
# series (GET /series) and pulls each via the working `series_ticker` filter,
# which is bounded per series and skips the null-series firehose entirely.


@dataclass(frozen=True)
class SeriesSnapshotResult:
    """The outcome of a series-targeted ingest run."""

    snapshot_id: str
    pulled_at: str
    min_settled_ts: int
    max_settled_ts: int
    series_count: int
    capped_series: int
    series_failed: int
    markets_pulled: int
    malformed: int
    sha256: str
    relpath: str
    audit: SurvivorshipAudit


def pull_series_markets(
    client: MarketSource,
    series_ticker: str,
    min_settled_ts: int,
    max_settled_ts: int,
    max_pages_per_endpoint: int | None = None,
) -> tuple[dict[str, dict[str, Any]], bool]:
    """Pull one series' settled markets (historical and live), window-filtered.

    Returns (by_ticker, capped). `by_ticker` is keyed by market ticker (deduped:
    a market settling near the cutoff can appear on both endpoints). Most series
    hold few markets, but a handful of high-frequency series (daily crypto and
    index price markets) hold tens of thousands; `max_pages_per_endpoint` bounds
    those so one series cannot dominate memory or time. `capped` is True if any
    endpoint hit the page cap.
    """
    by_ticker: dict[str, dict[str, Any]] = {}
    capped = False
    for historical in (True, False):
        pages = 0
        for page in client.iter_pages(
            historical=historical, status="settled", params={"series_ticker": series_ticker}
        ):
            pages += 1
            for market in page.get("markets", []):
                epoch = _settled_epoch(market)
                if epoch is None or not (min_settled_ts <= epoch <= max_settled_ts):
                    continue
                ticker = market.get("ticker")
                if ticker:
                    by_ticker[str(ticker)] = market
            if max_pages_per_endpoint is not None and pages >= max_pages_per_endpoint:
                capped = True
                break
    return by_ticker, capped


def _series_manifest_block(result: SeriesSnapshotResult) -> str:
    a = result.audit
    return (
        "\n[[snapshot]]\n"
        f'id = "{result.snapshot_id}"\n'
        f'pulled_at = "{result.pulled_at}"\n'
        f'mode = "series"\n'
        f"settled_window = [{result.min_settled_ts}, {result.max_settled_ts}]\n"
        f"series_count = {result.series_count}\n"
        f"capped_series = {result.capped_series}\n"
        f"series_failed = {result.series_failed}\n"
        f"markets_pulled = {result.markets_pulled}\n"
        f"malformed = {result.malformed}\n"
        f'sha256 = "{result.sha256}"\n'
        f'relpath = "{result.relpath}"\n'
        f"# survivorship audit (the dropped-row provenance)\n"
        f"labeled = {a.labeled}\n"
        f"traded = {a.traded}\n"
        f"never_traded = {a.never_traded}\n"
        f"not_finalized = {a.not_finalized}\n"
        f"void = {a.void}\n"
        f"scalar = {a.scalar}\n"
        f"unknown = {a.unknown}\n"
        f"missing_timeline = {a.missing_timeline}\n"
    )


def ingest_by_series(
    client: MarketSource,
    series_tickers: list[str],
    min_settled_ts: int,
    max_settled_ts: int,
    out_dir: Path,
    snapshot_id: str,
    pulled_at: str,
    manifest_path: Path,
    log_every: int = 500,
    max_pages_per_endpoint: int | None = None,
) -> SeriesSnapshotResult:
    """Pull every listed series' settled markets into one fingerprinted snapshot.

    STREAMS to disk: each market is written as it arrives (deduped via an
    in-memory ticker set, which is cheap relative to holding every row), and the
    survivorship audit is accumulated incrementally. This keeps memory bounded
    for a several-hundred-thousand-market pull. Each series is wrapped in its own
    error handler, so a transient API or network failure on one series is
    counted and skipped, not fatal to the whole run. The fingerprint is the
    SHA256 of the sorted unique tickers (a market-set identity, order invariant
    and memory cheap). Logs progress every `log_every` series.
    """
    from .survivorship import classify, is_traded

    seen: set[str] = set()
    counts: dict[str, int] = {
        b: 0
        for b in (
            "not_finalized", "void", "scalar", "unknown", "missing_timeline",
            "labeled", "traded", "never_traded",
        )
    }
    malformed = 0
    capped_series = 0
    series_failed = 0
    total = len(series_tickers)

    snap_dir = out_dir / snapshot_id
    snap_dir.mkdir(parents=True, exist_ok=True)
    snap_file = snap_dir / "markets.jsonl"

    with snap_file.open("w", encoding="utf-8") as fh:
        for i, series_ticker in enumerate(series_tickers, 1):
            try:
                rows_st, capped = pull_series_markets(
                    client, series_ticker, min_settled_ts, max_settled_ts,
                    max_pages_per_endpoint,
                )
            except Exception:  # noqa: BLE001 - one bad series must not kill the pull
                series_failed += 1
                rows_st, capped = {}, False
            if capped:
                capped_series += 1
            for ticker, market in rows_st.items():
                if ticker in seen:
                    continue
                seen.add(ticker)
                fh.write(json.dumps(market, sort_keys=True, separators=(",", ":")) + "\n")
                try:
                    contract = parse_market(market)
                except (KeyError, ValueError):
                    malformed += 1
                    continue
                bucket = classify(contract)
                counts[bucket] += 1
                if bucket == "labeled":
                    counts["traded" if is_traded(contract) else "never_traded"] += 1
            if i % log_every == 0:
                print(
                    f"  ...{i}/{total} series, {len(seen)} markets, "
                    f"{capped_series} capped, {series_failed} failed",
                    flush=True,
                )

    audit = SurvivorshipAudit(
        total=len(seen) - malformed,
        not_finalized=counts["not_finalized"],
        void=counts["void"],
        scalar=counts["scalar"],
        unknown=counts["unknown"],
        missing_timeline=counts["missing_timeline"],
        labeled=counts["labeled"],
        traded=counts["traded"],
        never_traded=counts["never_traded"],
    )
    audit.check_invariant()
    digest = hashlib.sha256(("\n".join(sorted(seen)) + "\n").encode("utf-8")).hexdigest()

    result = SeriesSnapshotResult(
        snapshot_id=snapshot_id,
        pulled_at=pulled_at,
        min_settled_ts=min_settled_ts,
        max_settled_ts=max_settled_ts,
        series_count=total,
        capped_series=capped_series,
        series_failed=series_failed,
        markets_pulled=len(seen),
        malformed=malformed,
        sha256=digest,
        relpath=f"{snapshot_id}/markets.jsonl",
        audit=audit,
    )
    with manifest_path.open("a", encoding="utf-8") as fh:
        fh.write(_series_manifest_block(result))
    return result
