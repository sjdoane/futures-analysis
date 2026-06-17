# ROADMAP

Phased plan for the Kalshi favorite-longshot-bias study. Each phase is independently reviewable and ends with a reviewer-agent pass before the work is presented. Phases do not start until the prior phase is reviewed and the open decisions for the next are settled.

Current state: Phase 0, 1, and 2 COMPLETE. The KILL GATE has fired: KILL, driven by capacity (criterion 3), on the gate window. The favorite-maker FLB edge is real and net-positive (one-sided 95 percent lower bound +2.19 percent, not decaying) but capacity-bound (median ~6-contract ceiling; 94.9 percent of favorite markets below the 200-contract minimum-viable size). Per the kill-early discipline this is a complete, reportable result and a STOP point. The committed artifact is [`results/gate/series-20260616T042821Z.json`](results/gate/series-20260616T042821Z.json). The variant family and the gate aggregation rules are frozen in [`PRE_REGISTRATION.md`](PRE_REGISTRATION.md). 203 offline tests, mypy strict, ruff, em-dash clean.

## Per-phase discipline (applies to every phase 1 and later)

1. Build the component plus tests, tests green.
2. Spawn an independent reviewer agent to hunt the failure modes that matter here: lookahead bias, train/test leakage, survivorship bias in the contract set, incorrect resolution-timing handling, and any result that depends on a parameter tuned on the test set. Report findings severity-ordered.
3. Address Critical and High findings before the phase is considered done.
4. Update README, ROADMAP, METHODOLOGY, the relevant ADR, and CHANGELOG in the same work block.
5. Small, atomic, conventional commits on a per-phase feature branch.

## Phase 0: Research and planning (COMPLETE, awaiting review)

- [x] Literature synthesis and four source notes ([`docs/research/`](docs/research/)).
- [x] Methodology spine ([`METHODOLOGY.md`](METHODOLOGY.md)).
- [x] Proposed design and architecture ([`docs/decisions/0001-study-design-and-architecture.md`](docs/decisions/0001-study-design-and-architecture.md)).
- [x] Kill criterion and the five validity disciplines fixed upfront.
- [x] Independent adversarial methodology-and-architecture review; High findings addressed in the docs (recorded in [`CHANGELOG.md`](CHANGELOG.md)).
- [x] Pre-registration of the variant family, threshold grid, strata, entry-time model, price-sampling rule, per-bin minimums, and kill-gate thresholds ([`PRE_REGISTRATION.md`](PRE_REGISTRATION.md)), frozen before any data is measured.
- [x] Design reviewed by the project owner; approved to proceed to Phase 1.

## Phase 1: Data layer (IN PROGRESS)

Data access verified: the live v2 API at `api.elections.kalshi.com` serves resolved markets, outcomes, prices, and `/historical/cutoff` read-only and unauthenticated; no data purchase is needed. A free API key (in `.env`) would raise the rate tier for a full-scale pull but is not required to build and smoke the loader. The real schema was reconnoitred and recorded in the microstructure note's "Live-API verification" section.

Fee schedule CONFIRMED from the official PDF (effective Feb 5, 2026): committed at `reference/`, encoded in `fee_schedule.py`. The owed visual confirmation is done; the maker fee is free on standard markets and charged only on the listed series. Scope confirmed general (all categories, both sides).

Built and committed (commit 8680bd9), all gates green (46 offline tests + 2 live smoke, mypy --strict, ruff, em-dash clean), and reviewed by an independent multi-agent adversarial pass with all verified-High findings fixed:
- [x] Kalshi API client (read-only, RSA-PSS signing, cursor pagination with a stuck-cursor guard, live/historical routing for markets AND candlesticks).
- [x] Dual-timestamp typed record with the structural outcome barrier AND the order-independent `price_as_of(t)` price barrier (candle interval-close semantics; first-touch disallowed; naive datetimes rejected).
- [x] Survivorship `partition` (`finalized` YES/NO with a timeline only; `void`/`scalar`/`unknown`/`missing_timeline` buckets; audit invariant) plus the entry-time `fillable_at` (the two-sided-quote conjunct that completes the primary calibration population).
- [x] Per-fill fee model with the immutable dated coefficient table; frozen category groups and horizon bands.

Built and committed (Phase 1 final component): the end-to-end ingest (`ingest.py` + `scripts/ingest_snapshot.py`) that routes the settled window, filters client-side, parses, partitions, writes a ticker-sorted fingerprinted JSONL snapshot, and records the per-segment audit in the manifest. Reviewed by an independent multi-agent pass; the Critical (per-segment cap accounting) and High findings (per-row parse wrapping, order-invariant fingerprint, cursor loop-protection, pull reconciliation) are fixed. A real live-only bounded run produced a snapshot (66 percent of recent settled markets never traded, confirming the fillable-universe primacy).
- [x] Fee schedule confirmed from the official PDF (effective Feb 5, 2026) and encoded.
- [x] End-to-end ingest with a real fingerprinted snapshot + manifest audit.

Phase 2 data acquisition (RESOLVED): `GET /historical/markets` ignores the settled-ts window and is a firehose of null-series auto-generated markets (a full descending scan to 2023 would be millions of rows, about 95 percent noise). The feasible path is a SERIES-TARGETED pull: `series_ticker` filtering works on the historical endpoint, there are 10,880 real series across all categories (one `GET /series` call), and pulling per series is bounded and skips the firehose. Implemented as `ingest_by_series` + `scripts/pull_by_series.py`, throttled to spare the live bot's shared rate budget. The full pull (all categories, 2023 to 2026-05-31) runs as a background job; its fingerprinted snapshot + manifest entry is the Phase 2 calibration input.

## Phase 2: Calibration measurement and the KILL GATE (COMPLETE; verdict KILL)

Computed on the FILLABLE universe and on the EARLY GATE WINDOW only (the post-gate span is reserved for validation, METHODOLOGY section 3.6).

Phase 2a, the statistical core (BUILT, tested, reviewed):
- [x] Reliability diagrams (equal-count primary, equal-width cross-check, B in {10,15,20}) with event-clustered Wilson intervals and a minimum realized-YES count per bin (`calibration/binning.py`, `calibration/reliability.py`).
- [x] Isotonic (PAVA) and lowess calibration maps (`calibration/maps.py`).
- [x] Formal tests: Spiegelhalter z-test (primary, classic and clustering-reduced), Murphy decomposition, Brier, per-bin binomial / cluster-aware score test with an across-bin Holm (and BH) correction, Hosmer-Lemeshow (subordinate) (`calibration/formal_tests.py`, `calibration/scores.py`).
- [x] Confidence intervals: Wilson, Clopper-Pearson, cluster-robust proportion and mean, cluster bootstrap, and the one-sided lower bounds the gate uses (`calibration/intervals.py`).
- [x] PSR/DSR reuse from `pit_backtest.analytics`, pinned by a reuse test (`calibration/analytics_reuse.py`).
- [x] Tests: each statistical helper against a hand-computed or literature value (145 offline tests). Independent reviewer pass done; findings fixed.

Phase 2b, the measurement on real data (DONE):
- [x] Candlestick pull for the gate-window traded subset (`scripts/pull_candlesticks.py`; historical routing; 36,345 markets pulled).
- [x] The consume pipeline (`analysis/`: load, enrich, candles, panel, cost, capacity, flb_surface, kill_gate, gate_run): stream the snapshot to the gate-window fillable universe, recover series/category, attach candles, build the panel across the frozen lead grid, cost the maker favorite side, quantify the FLB surface and the decay signals.
- [x] The three frozen kill-gate criteria evaluated per category and horizon and on the pooled primary; the committed artifact written.
- [x] Adversarial multi-agent review (design judge-panel + seven-dimension verified review); ten findings fixed; a real-data inverted-timeline anomaly handled.

KILL GATE RESULT (METHODOLOGY section 10): KILL. The net-of-cost favorite-maker edge SURVIVES criterion 1 (one-sided 95 percent lower bound +2.19 percent, positive across categories) and criterion 2 (no significant decay), but FAILS criterion 3: the volume-participation capacity ceiling is a median of about 6 contracts and 94.9 percent of favorite markets fall below the 200-contract minimum-viable size, at every category and horizon. The edge is real but capacity-bound on the thin 2023-2024 markets. The load-bearing caveat is that capacity is the dimension that differs most between the gate window and the current deeper market. A kill at the gate is a complete, reportable deliverable. STOP for a stop/continue decision.

## Phase 3: Cost model and strategy construction (NOT REACHED; gate killed)

- Per-fill fee model with the dated coefficient table; empirical spread model; (1-p) capital accounting; capacity caps.
- The declared, frozen strategy variant family and the maker non-fill model.
- Tests: a known trade produces a known fee to the cent; capacity caps bind as specified; the (1-p) capital accounting matches a hand calculation.

## Phase 4: Honest validation (PENDING)

- Walk-forward on `settlement_ts` (anchored primary, rolling check) with purge and embargo; CPCV paths.
- Per-variant net-of-cost return series at capacity-constrained size.
- DSR, PSR, MinTRL and the scorecard on the chosen variant.
- White reality check and Hansen SPA over the full family; Romano-Wolf StepM or MCS.
- Capacity curve and the dual survival verdict.
- Tests: the leakage guard on the walk-forward, the reality-check against a known null, the DSR against the repo's pinned value.

## Phase 5: The report (PENDING)

- The written report (Markdown, optionally rendered to PDF): methodology, calibration results with plots, the FLB quantification, the honest validation, the costs-and-capacity analysis, and the structural "why it exists and when it decays" section with the decay-signal results.
- Confidence intervals and stated limitations throughout; the conclusion states plainly where the edge is real and where it weakens.
- Reproducibility: a committed artifact and a regenerate path mirroring the engine's figure discipline.

## Kill-early note

The honest prior (research synthesis section 5) is a small, capacity-bound, possibly decaying or premium-not-edge result. The Phase 2 kill gate exists so that outcome is reached cheaply, before the exploitation and validation machinery is built. Reaching a well-reasoned null at the gate is success.
