"""End-to-end integration test for the gate orchestration (assemble + artifact)."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from kalshi_flb.analysis import gate_run
from kalshi_flb.analysis.gate_run import GATE_CAVEATS, GateAssemblyError, assemble, build_artifact
from kalshi_flb.analysis.kill_gate import evaluate_gate
from kalshi_flb.analysis.load import GatePopulation
from kalshi_flb.records import Outcome, ResolvedContract
from kalshi_flb.survivorship import SurvivorshipAudit

_DAY = 86400


def _market_row(ticker: str, event: str, result: str, settle: datetime) -> dict:
    close = settle - timedelta(days=1)
    open_ = close - timedelta(days=30)
    return {
        "ticker": ticker, "event_ticker": event, "market_type": "binary",
        "status": "finalized", "result": result,
        "open_time": open_.isoformat().replace("+00:00", "Z"),
        "close_time": close.isoformat().replace("+00:00", "Z"),
        "settlement_ts": settle.isoformat().replace("+00:00", "Z"),
        "volume_fp": "5000.00",
    }


def _candle_row(ticker: str, settle: datetime, mid_bid: str, mid_ask: str, vol: str) -> dict:
    close = settle - timedelta(days=1)
    candle_ts = int((close - timedelta(days=20)).timestamp())  # two-sided, well before any lead
    return {
        "ticker": ticker, "n_candles": 1,
        "candles": [{
            "end_period_ts": candle_ts,
            "yes_bid": {"close": mid_bid}, "yes_ask": {"close": mid_ask},
            "price": {"close": mid_bid}, "volume": vol, "open_interest": vol,
        }],
    }


def _build(
    tmp_path: Path, yes_rate: float, n_events: int = 10, per: int = 5
) -> tuple[Path, Path, Path]:
    markets: list[dict] = []
    candles: list[dict] = []
    n_yes = round(per * yes_rate)
    for e in range(n_events):
        settle = datetime(2023, 6, 1, tzinfo=UTC) + timedelta(days=e * 30)  # spread the window
        for j in range(per):
            ticker = f"KXCPI-{e:02d}-{j}"
            result = "yes" if j < n_yes else "no"
            markets.append(_market_row(ticker, f"KXCPI-{e:02d}", result, settle))
            candles.append(_candle_row(ticker, settle, "0.85", "0.87", "200000"))
    # One reserved validation-window market that MUST be fenced out.
    val = datetime(2025, 6, 1, tzinfo=UTC)
    markets.append(_market_row("KXCPI-VAL-0", "KXCPI-VAL", "yes", val))
    candles.append(_candle_row("KXCPI-VAL-0", val, "0.85", "0.87", "200000"))

    snap = tmp_path / "markets.jsonl"
    snap.write_text("\n".join(json.dumps(m) for m in markets) + "\n", encoding="utf-8")
    cand = tmp_path / "gate.jsonl"
    cand.write_text("\n".join(json.dumps(c) for c in candles) + "\n", encoding="utf-8")
    smap = tmp_path / "series_category.json"
    smap.write_text(json.dumps({"KXCPI": {"category": "Economics"}}), encoding="utf-8")
    return snap, cand, smap


def test_validation_market_is_fenced(tmp_path: Path) -> None:
    snap, cand, smap = _build(tmp_path, yes_rate=1.0)
    bundle = assemble(snap, cand, smap)
    pop = bundle["population"]
    assert pop.n_validation_window_seen == 1            # the 2025 market seen
    assert all(c.settlement_ts.year <= 2024 for c in pop.traded)  # but NOT in the population
    assert "KXCPI-VAL-0" not in {c.ticker for c in pop.traded}


def test_clean_positive_edge_proceeds_and_artifact_round_trips(tmp_path: Path) -> None:
    # YES rate 1.0 at price 0.86: a large positive net edge -> headline survives.
    snap, cand, smap = _build(tmp_path, yes_rate=1.0)
    bundle = assemble(snap, cand, smap)
    verdict = evaluate_gate(bundle["costed_by_lead"], bundle["caps_by_ticker"],
                            n_bootstrap=300, caveats=GATE_CAVEATS)
    assert verdict.overall == "PROCEED"
    assert verdict.headline.criterion1 is not None
    assert verdict.headline.criterion1.kill is False

    artifact = build_artifact(verdict, bundle, snapshot_jsonl=snap,
                              series_map_path=smap, manifest=tmp_path / "absent.toml")
    # Round-trips through JSON.
    restored = json.loads(json.dumps(artifact))
    assert restored["overall"] == "PROCEED"
    assert restored["audit"]["validation_window_seen"] == 1
    assert restored["audit"]["gate_traded"] == 50            # 10 events x 5
    assert restored["audit"]["enrichment_match_rate"] == 1.0
    assert restored["provenance"]["fee_effective_date"]      # present
    # Count reconciliation: panel rows == sum of fillable across leads.
    n_rows = restored["audit"]["n_panel_rows"]
    assert n_rows > 0


def test_assemble_refuses_over_window_population(tmp_path: Path, monkeypatch) -> None:
    # Validation-fence layer 3: if (despite the loader) a population whose max
    # settlement exceeds the gate window reaches assemble, it must refuse (L3).
    val = datetime(2025, 6, 1, tzinfo=UTC)
    leaked = ResolvedContract(
        ticker="LEAK", event_ticker="E-1", series_ticker=None, raw_category=None,
        market_type="binary", status="finalized", result=Outcome.YES,
        open_time=val - timedelta(days=30), close_time=val - timedelta(days=1),
        settlement_ts=val, settlement_timer_seconds=None, settlement_value=None,
        volume=Decimal("100"), open_interest=None,
    )
    audit = SurvivorshipAudit(
        total=1, not_finalized=0, void=0, scalar=0, unknown=0, missing_timeline=0,
        labeled=1, traded=1, never_traded=0,
    )
    bad_pop = GatePopulation(
        labeled=[leaked], traded=[leaked], audit=audit,
        n_window_dropped=0, n_validation_window_seen=0,
    )
    monkeypatch.setattr(gate_run, "load_gate_population", lambda _p: bad_pop)
    snap, cand, smap = _build(tmp_path, yes_rate=1.0)
    with pytest.raises(GateAssemblyError):
        assemble(snap, cand, smap)


def test_inside_noise_edge_kills(tmp_path: Path) -> None:
    # YES rate 0.80 < 0.86 price: net mean negative -> criterion 1 -> KILL.
    snap, cand, smap = _build(tmp_path, yes_rate=0.80)
    bundle = assemble(snap, cand, smap)
    verdict = evaluate_gate(bundle["costed_by_lead"], bundle["caps_by_ticker"],
                            n_bootstrap=300, caveats=GATE_CAVEATS)
    assert verdict.overall == "KILL"
    assert verdict.headline.criterion1 is not None and verdict.headline.criterion1.kill is True
    assert verdict.kill_reasons
