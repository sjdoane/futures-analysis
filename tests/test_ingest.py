"""Ingest orchestration tests with a fake client (no network)."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from kalshi_flb.client import cutoff_date_to_ts
from kalshi_flb.ingest import (
    ingest_by_series,
    ingest_snapshot,
    pull_series_markets,
    pull_settled,
)

CUTOFF = "2026-04-16T00:00:00Z"
CUTOFF_TS = cutoff_date_to_ts(CUTOFF)


def _ts(iso_date: str) -> int:
    return int(datetime.fromisoformat(iso_date).replace(tzinfo=UTC).timestamp())


# windows aligned to the sample settlement dates below
LMIN, LMAX = _ts("2026-05-01"), _ts("2026-05-31")          # live-only (post-cutoff)
SMIN, SMAX = _ts("2026-04-01"), _ts("2026-05-31")          # straddles the cutoff


def _market(
    ticker: str,
    status: str,
    result: str,
    volume: str | None,
    settled: str = "2026-05-10T23:00:00Z",
) -> dict[str, Any]:
    return {
        "ticker": ticker,
        "event_ticker": "E",
        "series_ticker": "S",
        "category": "Politics",
        "market_type": "binary",
        "status": status,
        "result": result,
        "open_time": "2026-05-01T00:00:00Z",
        "close_time": "2026-05-10T20:00:00Z",
        "settlement_ts": settled,
        "volume_fp": volume,
    }


class FakeClient:
    """Yields a fixed page per segment; records the segment calls."""

    def __init__(
        self, live: list[dict[str, Any]], historical: list[dict[str, Any]] | None = None
    ) -> None:
        self.live = live
        self.historical = historical or []
        self.calls: list[tuple[bool, dict[str, Any] | None]] = []

    def historical_cutoff(self) -> dict[str, Any]:
        return {"market_settled_ts": CUTOFF}

    def iter_pages(
        self,
        *,
        historical: bool = False,
        status: str | None = None,
        params: dict[str, Any] | None = None,
        page_limit: int = 1000,
    ) -> Iterator[dict[str, Any]]:
        self.calls.append((historical, params))
        markets = self.historical if historical else self.live
        yield {"markets": markets, "cursor": None}


# live-window sample (settle 2026-05-10)
SAMPLE = [
    _market("KX-A", "finalized", "yes", "100"),   # labeled, traded
    _market("KX-B", "finalized", "no", None),     # labeled, never traded
    _market("KX-C", "finalized", "void", "5"),    # void
    _market("KX-D", "active", "", "5"),           # not finalized
]
# historical-window sample (settle 2026-04-10, inside [2026-04-01, 2026-04-15])
HSAMPLE = [
    _market(f"KXH-{i}", "finalized", "yes", "10", settled="2026-04-10T12:00:00Z")
    for i in range(4)
]


def test_pull_routes_both_segments_when_window_straddles_cutoff() -> None:
    client = FakeClient(live=SAMPLE, historical=[])
    rows, got_cutoff, segments = pull_settled(client, SMIN, SMAX)
    assert [h for h, _ in client.calls] == [True, False]  # historical, then live
    assert got_cutoff == CUTOFF_TS
    assert len(rows) == len(SAMPLE)
    assert [s.historical for s in segments] == [True, False]
    assert not any(s.capped or s.skipped for s in segments)


def test_cap_in_first_segment_marks_later_segment_skipped() -> None:
    """A capped straddling run must record the live segment as skipped, not census."""
    client = FakeClient(live=SAMPLE, historical=HSAMPLE)
    rows, _, segments = pull_settled(client, SMIN, SMAX, max_markets=2)
    assert len(rows) == 2
    hist, live = segments
    assert hist.historical and hist.capped and hist.pulled == 2
    assert (not live.historical) and live.skipped and live.pulled == 0
    # the live segment was never even queried (only the historical call happened)
    assert client.calls == [(True, {"min_settled_ts": SMIN, "max_settled_ts": CUTOFF_TS - 1})]


def test_out_of_window_rows_are_filtered_client_side() -> None:
    """A market settled outside the window is dropped, not written."""
    outside = _market("KX-LATE", "finalized", "yes", "100", settled="2026-07-01T00:00:00Z")
    client = FakeClient(live=[*SAMPLE, outside])
    rows, _, segments = pull_settled(client, LMIN, LMAX)
    tickers = {r["ticker"] for r in rows}
    assert "KX-LATE" not in tickers
    assert len(rows) == len(SAMPLE)
    assert segments[0].filtered_out == 1


def test_ingest_writes_snapshot_audit_and_manifest(tmp_path: Path) -> None:
    client = FakeClient(live=SAMPLE)
    manifest = tmp_path / "manifest.toml"
    manifest.write_text("[source]\n", encoding="utf-8")
    out_dir = tmp_path / "snapshots"

    result = ingest_snapshot(
        client,
        min_settled_ts=LMIN,
        max_settled_ts=LMAX,
        out_dir=out_dir,
        snapshot_id="test-snap",
        pulled_at="2026-06-15T12:00:00Z",
        manifest_path=manifest,
    )

    snap = out_dir / "test-snap" / "markets.jsonl"
    assert snap.exists()
    assert len(snap.read_text(encoding="utf-8").strip().splitlines()) == 4

    assert result.audit.labeled == 2
    assert result.audit.traded == 1
    assert result.audit.never_traded == 1
    assert result.audit.void == 1
    assert result.audit.not_finalized == 1
    assert result.malformed == 0
    assert result.partial is False
    result.audit.check_invariant()

    manifest_text = manifest.read_text(encoding="utf-8")
    assert "[[snapshot]]" in manifest_text
    assert result.sha256 in manifest_text
    assert "segments = [" in manifest_text
    assert len(result.sha256) == 64


def test_malformed_row_is_counted_not_fatal(tmp_path: Path) -> None:
    # in-window (passes the filter) but no ticker -> KeyError in parse
    bad = {"status": "finalized", "result": "yes", "settlement_ts": "2026-05-10T23:00:00Z"}
    client = FakeClient(live=[*SAMPLE, bad])
    manifest = tmp_path / "m.toml"
    manifest.write_text("", encoding="utf-8")
    result = ingest_snapshot(
        client, LMIN, LMAX, tmp_path / "s", "s", "t", manifest
    )
    assert result.markets_pulled == 5       # the bad row passes the window filter
    assert result.malformed == 1            # but fails parse, counted not fatal
    assert result.audit.total == 4          # only the parseable rows are partitioned
    result.audit.check_invariant()


def test_snapshot_hash_is_order_invariant(tmp_path: Path) -> None:
    """Permuting the pull order must not change the fingerprint (set, not order)."""
    manifest = tmp_path / "m.toml"
    manifest.write_text("", encoding="utf-8")
    r1 = ingest_snapshot(
        FakeClient(live=SAMPLE), LMIN, LMAX, tmp_path / "a", "s", "t", manifest
    )
    r2 = ingest_snapshot(
        FakeClient(live=list(reversed(SAMPLE))), LMIN, LMAX, tmp_path / "b", "s", "t", manifest
    )
    assert r1.sha256 == r2.sha256
    assert r1.markets_pulled == len(SAMPLE)


def test_max_markets_cap_live_only() -> None:
    client = FakeClient(live=SAMPLE)
    rows, _, segments = pull_settled(client, LMIN, LMAX, max_markets=2)
    assert len(rows) == 2
    assert len(segments) == 1 and segments[0].capped


class FakeSeriesClient:
    """Returns a series' markets on both endpoints (to exercise dedup)."""

    def __init__(self, by_series: dict[str, list[dict[str, Any]]]) -> None:
        self.by_series = by_series

    def historical_cutoff(self) -> dict[str, Any]:
        return {"market_settled_ts": CUTOFF}

    def iter_pages(
        self,
        *,
        historical: bool = False,
        status: str | None = None,
        params: dict[str, Any] | None = None,
        page_limit: int = 1000,
    ) -> Iterator[dict[str, Any]]:
        st = (params or {}).get("series_ticker")
        yield {"markets": self.by_series.get(st, []), "cursor": None}


def test_pull_series_markets_dedups_and_window_filters() -> None:
    outside = _market("KX-LATE", "finalized", "yes", "1", settled="2026-07-01T00:00:00Z")
    client = FakeSeriesClient({"KX-S1": [*SAMPLE, outside]})
    got, capped = pull_series_markets(client, "KX-S1", LMIN, LMAX)
    # 4 in-window SAMPLE markets, deduped across the two endpoint pulls; KX-LATE filtered
    assert set(got) == {"KX-A", "KX-B", "KX-C", "KX-D"}
    assert capped is False


def test_ingest_by_series_aggregates_across_series(tmp_path: Path) -> None:
    client = FakeSeriesClient({"KX-S1": SAMPLE[:2], "KX-S2": SAMPLE[2:]})
    manifest = tmp_path / "m.toml"
    manifest.write_text("", encoding="utf-8")
    result = ingest_by_series(
        client, ["KX-S1", "KX-S2"], LMIN, LMAX,
        tmp_path / "snaps", "ser-test", "2026-06-15T00:00:00Z", manifest,
    )
    assert result.series_count == 2
    assert result.markets_pulled == 4
    assert result.audit.labeled == 2
    assert result.audit.traded == 1
    result.audit.check_invariant()
    text = manifest.read_text(encoding="utf-8")
    assert 'mode = "series"' in text
    assert result.sha256 in text
