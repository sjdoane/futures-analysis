# Kalshi favorite-longshot-bias study

A research study answering one question: is the favorite-longshot bias (FLB) in Kalshi prediction markets exploitable after realistic transaction costs and capacity limits?

It is a self-contained research artifact. It vendors a small, audited statistics layer (the deflated Sharpe and the stationary block bootstrap, pure standard library) and adds the prediction-market-specific pieces: a lookahead-safe Kalshi data layer, calibration measurement, a Kalshi cost model, and the kill gate. It is a teaching and research artifact, not a trading system, and it is independent of any live trading.

**The written report is [REPORT.md](REPORT.md).** It presents the question, the methodology, the calibration and favorite-longshot-bias results with figures, the cost and capacity analysis, the kill-gate verdict, and the conclusion.

## Current state

Phases 0, 1, and 2 are complete and reviewed. The analysis plan is frozen in [PRE_REGISTRATION.md](PRE_REGISTRATION.md). Data access is verified against the live Kalshi API (`api.elections.kalshi.com`, read-only, no purchase needed).

The KILL GATE has fired: **KILL**. On the 2023-2024 gate window, the favorite-longshot bias is real and net-positive as a maker (the net-of-cost favorite-maker edge has a one-sided 95 percent lower bound of +2.19 percent and is not decaying), but it is CAPACITY-BOUND: the median favorite market absorbs only about 6 contracts and 94.9 percent fall below the 200-contract minimum-viable size, at every category and horizon. The binding constraint is capacity, the one dimension that differs most between the thin gate window and the current deeper market. Per the kill-early discipline this is a complete, reportable result and a stop point. The committed verdict artifact is [`results/gate/series-20260616T042821Z.json`](results/gate/series-20260616T042821Z.json); the calibration core is in [`src/kalshi_flb/calibration/`](src/kalshi_flb/calibration/) and the gate consume side in [`src/kalshi_flb/analysis/`](src/kalshi_flb/analysis/). The deliverables to read first are the methodology, the pre-registration, and the proposed design.

## The honest framing

The primary deliverable is a defensible written report, not an impressive return number. A well-reasoned null result is a success; an overfit high-Sharpe backtest is a failure.

The literature already establishes that the FLB exists on Kalshi (Burgi, Deng, Whelan 2026). The open question is exploitability after costs and capacity, and the honest prior is that the edge is small, capacity-bound, concentrated on the favorite end as a maker (limit-order provider), and possibly either decaying or a compensated adverse-selection premium rather than a free lunch. The study is built around a kill gate after the calibration phase, so that if the bias net of the cost floor is already inside the noise, we stop before building the exploitation machinery.

## What this study does

1. Ingests resolved Kalshi contracts at scale into a documented, lookahead-safe data layer.
2. Measures calibration: predicted price versus realized YES frequency, binned, with confidence intervals and formal tests, stratified by category and time-to-resolution.
3. Quantifies the FLB specifically, and tests whether it is decaying.
4. Constructs the simplest strategy that exploits the measured bias.
5. Validates honestly: strict walk-forward, explicit costs, capacity analysis, deflated Sharpe, and a data-snooping correction (White reality check and Hansen SPA) over a declared variant family.
6. Reports why the bias exists structurally and under what conditions it should decay.

## How to run

The study is a self-contained, uv-managed package. The audited PSR/DSR and
bootstrap layer is vendored (pure standard library), so there is no dependency on
any other package:

```
uv venv
uv pip install -e ".[dev,auth,analysis,figures]"
uv run pytest -q                      # 203 offline tests; live tests skip when offline
uv run mypy
uv run ruff check src tests
```

The data pull is read-only and throttled to spare the live API key's rate budget:

```
uv run python scripts/pull_by_series.py --min-settled 2023-01-01 --max-settled 2026-05-31
```

## Reading order

1. This README.
2. [`docs/research/0001-favorite-longshot-bias.md`](docs/research/0001-favorite-longshot-bias.md), the literature synthesis, then its four source notes under [`docs/research/sources/`](docs/research/sources/).
3. [`METHODOLOGY.md`](METHODOLOGY.md), the measurement and validation design, including the five validity disciplines and the kill criterion.
4. [`docs/decisions/0001-study-design-and-architecture.md`](docs/decisions/0001-study-design-and-architecture.md), the proposed code architecture and the alternatives considered.
5. [`ROADMAP.md`](ROADMAP.md), the phases, the kill gate, and the per-phase review discipline.

## Relationship to the equity engine

The engine's binary (bar loop, corporate actions, Sharadar adapters) is not reused: prediction-market binary contracts are a different instrument. What is reused is the statistics layer, by import, and the methodology discipline (structural lookahead protection, the scorecard, honest reporting of inconvenient results). See [`METHODOLOGY.md`](METHODOLOGY.md) section 9 for the precise reuse map.
