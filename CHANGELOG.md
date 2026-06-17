# Changelog

All notable changes to the Kalshi favorite-longshot-bias study. This study is versioned independently of the equity engine.

## [Unreleased]

### Capacity probe: is the gate's kill regime-specific? (2026-06-16, post-gate)

An outcome-blind probe of whether the gate's capacity kill (the binding constraint) also binds on the deeper current market. STRICT discipline: it measures only market microstructure (the entry quote and the traded volume), never a resolution, calibration, or strategy return, so it does not consume the reserved 2025-2026 validation window's predictive information; the FLB edge on 2025-2026 remains unmeasured and reserved. Reproducible via `scripts/probe_capacity_2025.py`, `scripts/probe_favorite_capacity.py`, and `scripts/pull_candlesticks.py` (generalized with `--min-settled`/`--max-settled`/`--sample`/`--seed`); the findings and caveats are in `results/capacity_probe_2025.md`.

Finding: the kill is PARTIALLY regime-specific. The overall 2025-2026 market is 2 to 3 times deeper than the gate window (median volume-participation ceiling 26.7 to 60.8 contracts; the fraction clearing the 200-contract minimum 14.2 to 33.5 percent; Sports exploded from 4 markets to 769,147). But on the favorite band the gate actually killed (price at or above 0.85 at the 3-day lead), a 20,000-market 2025 sample (382 favorites) shows the MEDIAN favorite still absorbs only about 15 contracts (versus the gate's 6.3) with 18.3 percent clearing 200. So the pre-registered uniform strategy is capacity-bound in both regimes (the kill holds), while a narrow capacity-managed deep-favorite corner (about 18 percent, understated because Crypto and Financials were excluded at pull) is viable and would have to be validated out-of-sample in Phase 4.

### Phase 2b: the gate measurement and the KILL verdict (2026-06-16)

The consume side that turns the snapshot and the candle pull into the calibration panel, the FLB surface, and the three frozen kill-gate criteria, plus the real-data gate run. New package `src/kalshi_flb/analysis/` (load, enrich, candles, panel, cost, capacity, flb_surface, kill_gate, gate_run) and scripts (`pull_candlesticks.py`, `enrich_series.py`, `run_gate.py`). 203 offline tests, `mypy --strict` and `ruff` clean, em-dash clean.

Data acquired: a series-targeted candlestick pull fetched 1-hour candles for the gate-window traded markets (36,345 pulled, 880 errors, 1,156 empty). The markets snapshot yields 37,225 gate-window finalized YES/NO markets, 26,643 traded, of which 25,917 attach candles. Series/category enrichment (a one-call `GET /series` map committed to `results/series_category.json`) matches 99.98 percent. The gate window (2023-2024) is the early-Kalshi regime: about 58 percent Weather, almost no Sports, with Crypto and Financials excluded at pull, so it differs in CATEGORY COMPOSITION (not only calendar time) from the reserved 2025-2026 validation window.

Design and review discipline (per ROADMAP per-phase rule 2): a three-way judge-panel designed the module set and a synthesizer reconciled it against the real data; then a seven-dimension adversarial review with independent per-finding verification ran on the implementation. It confirmed the lookahead barriers and the cost arithmetic are correct (no Critical) and raised ten findings, all fixed in the same session:
- (High) tight close-to-settlement-gap markets aborted the run when the benign one-hour pull overshoot candle landed past settlement: the price barrier is `close_time`, so post-close candles within the pull margin are now dropped-and-counted and only a candle beyond the margin raises.
- (High) the cluster-robust slope-SE degeneracy guard was dead code (a near-collinear cell gave a ~1e-17 SE that the `se > 0` test missed, manufacturing a spurious criterion-2 kill): the guard is now scale-aware and criterion 2 requires at least three event clusters.
- (Medium) a degenerate bid=ask=0 candle was treated as a tradeable price of zero and aborted the run: `two_sided_mid` now returns None for a non-positive mid (a genuine 0.00/0.01 extreme keeps its positive mid).
- (Medium) the spec's material-fraction overall-verdict trigger was dropped and the candle fingerprint was price-blind: the verdict now kills if the primary kills OR a material fraction of powered category cells kill (frozen in the pre-registration), and the fingerprint hashes the candle prices.
- (Low) the favorite band is now inclusive of the threshold ("at or above"); the panel validation-fence guards are explicit raises (not strippable asserts) with tests; the per-lead cells no longer double-count the primary lead; and the series-prefix join now matches the longest series-map key so dashed series tickers resolve correctly.
A real-data anomaly surfaced on the first gate run and was fixed: a market with an inverted timeline (settlement before close, entry time falling in the reserved validation window) is now dropped-and-counted as an anomaly rather than aborting the run, with the validation-window settlement leak kept as an explicit raise.

THE KILL-GATE VERDICT (gate window, fillable universe, maker favorite side, threshold 0.85, primary lead 3 days): KILL. The verdict is robust to the bootstrap count and is driven by capacity, not by the edge being inside the noise:
- Criterion 1 SURVIVES: the net-of-cost favorite-maker edge is positive, net mean +2.78 percent per dollar with a one-sided 95 percent event-clustered lower bound of +2.19 percent (the bootstrap cross-check agrees at +2.17 percent), over 1,601 favorite observations in 710 events. The edge is positive across categories (Politics +4.75, Economics +2.36, Weather +1.71, Other +1.48 percent lower bounds; Entertainment about zero; Financials underpowered). The gross calibration gap by price decile shows the classic FLB shape: favorites (0.6 to 0.9) realize four to seven points above price.
- Criterion 2 SURVIVES: no significant decay (calendar slope slightly positive, p about 0.20).
- Criterion 3 KILLS: the volume-participation capacity ceiling is a median of about 6 contracts and 94.9 percent of the favorite markets fall below the 200-contract minimum-viable size; capacity binds at every category and every horizon (even the most liquid near-close horizon has a median ceiling of about 49). A proxy-driven kill is robust (the true ceiling, the minimum of volume, depth, and the position limit, is at most the volume proxy).

The reading is the honest prior confirmed: the favorite-longshot bias on Kalshi is real and net-positive as a maker on the free-maker long tail, but it is capacity-bound below an investable size on the thin 2023-2024 markets. The kill is on the one dimension (capacity) that differs most between the gate window and the current deeper market, which is recorded as the load-bearing caveat. The committed artifact (`results/gate/series-20260616T042821Z.json`) carries the full per-cell verdicts, the reliability summary, the decay signals, the audit chain, and the data provenance (snapshot, candle, and series-map fingerprints; fee effective date; frozen lead grid). A kill at the gate is a complete, reportable, success-shaped deliverable; the pre-registration was amended (dated, before scoring) to freeze the lead-time grid, the cost arithmetic, the capacity proxy, and the gate aggregation rules.

### Phase 2: Calibration measurement modules (2026-06-15)

Built the calibration statistical core (the kill-gate inputs) as `src/kalshi_flb/calibration/`, every helper a transcription of a cited method in `docs/research/sources/calibration-and-validation-stats.md` and tested against a hand-computed or literature value (the brief requires this). 79 new tests, 145 total offline, `mypy --strict` and `ruff` clean, em-dash clean.

Modules:
- `intervals.py`: Wilson score (primary) and Clopper-Pearson (the conservative cross-check at the longshot extremes); event-cluster-robust proportion variance and effective N (the ratio/linearization estimator; singleton clusters give effective_n = n-1 exactly, mutually-exclusive siblings inflate it above n); cluster-robust and cluster-bootstrap mean intervals for the net edge; and explicit ONE-sided lower bounds for all of the above, the kill-gate criterion-1 quantity.
- `formal_tests.py`: Spiegelhalter z (primary global test, classic and event-cluster-robust), Hosmer-Lemeshow (subordinate), per-bin exact binomial and the cluster-aware proportion score test, Holm-Bonferroni (primary) and Benjamini-Hochberg multiplicity corrections.
- `scores.py`: Brier, the Murphy reliability/resolution/uncertainty decomposition (with the within-bin grouping residual reported, not hidden), ECE/MCE (descriptive only).
- `binning.py`: equal-count (primary) and equal-width bin edges with tie de-duplication, bin assignment that rejects out-of-range prices, and the per-bin minimum-realized-count flag (30, per PRE_REGISTRATION section 7).
- `maps.py`: isotonic regression via weighted pool-adjacent-violators (the monotone trading map) and Cleveland lowess (the assumption-light overlay).
- `reliability.py`: assembles the diagram (binning + clustered Wilson + cluster-aware per-bin localizer + Holm + clustered Spiegelhalter), recording the clustering fallbacks honestly.
- `analytics_reuse.py`: the engine's PSR/DSR/MinTRL and stationary bootstrap, re-exported through one seam (METHODOLOGY section 9), with a test pinning the canonical Bailey-LdP DSR example (0.766). The engine is installed editable `--no-deps`, so the study venv reuses only the pure-stdlib analytics layer and does not inherit the engine's polars/pandas pins; numpy/scipy are the new `analysis` extra.

An independent adversarial reviewer agent re-derived every statistical formula (against scipy primitives, closed forms, and R's `p.adjust`) and confirmed all are mathematically correct. Findings addressed in the same session:
- (High) the interval helpers were all two-sided while kill criterion 1 is a one-sided 95 percent lower bound: added explicit `wilson_lower_bound`, `wilson_lower_bound_clustered`, `cluster_robust_mean_lower_bound`, `cluster_bootstrap_mean_lower_bound`, and `z_for_one_sided`, each with a test pinning the one-sided convention (1.645, not 1.96), so the gate cannot be miswired.
- (Medium) the per-bin binomial localizer ignored within-bin event clustering while the same bin's Wilson interval accounted for it: `compute_reliability` now uses the cluster-aware proportion score test on the effective N for clustered bins (matching the Wilson error bars), falling back to the exact binomial only on unclustered integer counts.
- (Low) degenerate all-YES/all-NO bins were flagged `clustered=True` despite no clustering being applied: the flag is now honest (set only when the between-cluster variance is positive); the lowess robustness-iteration docstring off-by-one was corrected; `assign_bins` now raises on out-of-range prices rather than silently clamping a malformed feed.

### Phase 2 prep: data acquisition strategy (2026-06-15)

Sized the full historical pull and found the naive window approach is impractical, then found the feasible path:
- The historical market-listing endpoint is a firehose: 5000 markets span only about 3 hours of settlements near the cutoff (auto-generated multivariate markets with null series_ticker). Reaching 2023 by descending scan would mean pulling on the order of millions of markets, about 95 percent never-traded noise. The live endpoint returns nothing for pre-cutoff windows.
- The feasible path (verified): `series_ticker` filtering DOES work on `/historical/markets`. There are 10,880 real series across all categories (one `GET /series` call, no pagination), only 12 MVE-prefixed. A series-targeted pull is bounded per series and skips the null-series firehose entirely.
- Added `ingest_by_series` / `pull_series_markets` (`ingest.py`) and `scripts/pull_by_series.py`: enumerate the series, pull each via the working filter, dedup across endpoints, client-side window-filter, write one ticker-sorted fingerprinted snapshot. Added a per-request throttle (`KalshiClient(request_delay=...)`) to leave rate-limit headroom for the live bot that shares the key. Tested with a fake client; 69 offline tests, mypy strict, ruff, em-dash clean.

### Phase 1: Data layer (2026-06-15)

End-to-end ingest (the final Phase 1 component): `ingest.py` + `scripts/ingest_snapshot.py` route the settled window, page through markets, filter client-side, parse and partition, write a ticker-sorted fingerprinted JSONL snapshot, and record the per-segment survivorship audit in the committed manifest. A real bounded run against the live API produced a snapshot (60 to 66 percent of recent settled markets never traded, confirming the fillable-universe primacy with real data).

An independent multi-agent review ran before commit; the Critical and High findings are fixed:
- (Critical) the `max_markets` cap stopped the first segment and silently dropped later segments while the artifact read as a census: the cap is now accounted PER SEGMENT, later segments are marked `skipped`, and a `partial` flag marks any non-census run.
- (High) `parse_market` was not wrapped per row (one malformed row aborted the pull, contradicting its docstring): parsing is now wrapped and malformed rows are counted.
- (High) the SHA256 fingerprint depended on cursor arrival order: rows are now ticker-sorted before hashing, so the fingerprint depends on the SET of markets (order-invariant test added).
- (High) the cursor guard could loop on a multi-step cycle: replaced with a seen-cursor set that stops on null or any repeat without dropping pages.
- (High/verified blocker) `GET /historical/markets` IGNORES the settled-ts window filter and returns descending from the cutoff (verified 2026-06-15): the loader now filters the window CLIENT-SIDE with a descending early-stop, and resolving the correct historical parameter is flagged as a Phase 2 prerequisite.
- Plus: per-segment page/pull/filter counts in the manifest, the `Retry-After` cap, and client retry/backoff on 429.

Authenticated access (higher rate tier): `credentials.py` loads a Kalshi API key (RSA key id plus PEM) from the gitignored study `.env` and builds a signed client. The key is used ONLY to sign GET market-data requests; the study never places an order or touches a portfolio-write endpoint. Verified read-only (an auth-gated endpoint returns 200, signature valid) and confirmed the rate-tier benefit: an authenticated pull fetched 5000 markets across 6 pages with no 429, where the anonymous tier rate-limited at 3 pages. The `.env` and any PEM are gitignored; no secret is committed. RSA signing is type-narrowed for mypy strict; `cryptography` is the optional `auth` extra.

Fee schedule CONFIRMED (the owed Rule-6 verification): the project owner supplied the official Kalshi fee PDF (effective Feb 5, 2026), committed at `reference/kalshi-fee-schedule-2026-02-05.pdf` with a transcribed `reference/fee-schedule-2026-02-05.md` and a structured `src/kalshi_flb/fee_schedule.py` (dated, keyed by series). The PDF forced one material correction to the cost model: the maker fee is the exception, not the rule. It is FREE on standard/unlisted markets and charged (0.0175) only on the ~70 listed maker-fee series, with 0.035 taker (0.00875 maker on KXINXY/KXNASDAQ100Y) for the index series and a no-fee set. `fees.py` was rebuilt around the per-series table; the favorite-end maker edge is therefore fee-free on the long tail, which becomes a central capacity-versus-edge tension for the report. Scope confirmed general (all categories, both sides). Tests updated; 55 offline tests pass, mypy --strict and ruff clean.

Added the `kalshi_flb` package (a standalone, uv-managed sibling with its own isolated venv, deliberately not touching the engine's determinism-pinned pyproject):
- `records.py`: the lookahead barriers. The outcome barrier (`outcome_at`/`label_at` gated on `settlement_ts`, missing-settlement treated as never-knowable) and the price barrier (`price_as_of`, order-independent, reading only candles whose interval close is at or before the decision time). Both reject naive (non-tz-aware) reference times.
- `parse.py`, `money.py`: real-schema parsing (the `_dollars`/`_fp` decimal strings to Decimal, never float; empty strings and unknown `result` values handled without crashing the loader).
- `survivorship.py`: `partition` (finalized YES/NO with a timeline; `traded` volume gate; `void`/`scalar`/`unknown`/`missing_timeline` buckets with an audit invariant) and `fillable_at` (the entry-time two-sided-quote conjunct that completes the primary calibration population).
- `fees.py`: the per-fill `ceil(k*C*P*(1-P))` fee with a dated, immutable coefficient table (taker 0.07, maker 0.0175, INX/NASDAQ100 0.035 by ticker-prefix match).
- `client.py`: a read-only API client (cursor pagination with a stuck-cursor guard, live-vs-historical routing for both markets and candlesticks, RSA-PSS signing, the cutoff-date-to-epoch helper).
- `categories.py`, `horizons.py`: the frozen category groups (crypto kept distinct from financials) and horizon bands.
- 46 offline unit tests plus 2 live API smoke tests (skip cleanly offline), `mypy --strict` clean (9 modules), `ruff` clean, em-dash clean.

Verified against real data (Rule 6): the live API host is `api.elections.kalshi.com`, schema confirmed, `/historical/cutoff` at 2026-04-16, the live exchange-status and settled-page pulls exercised by the live tests.

Review: an independent multi-agent adversarial review (5 dimensions, with verification of every High finding) ran before commit. Findings and resolutions:
- (verified High) `get_candlesticks` had no historical routing, but the gate window predates the cutoff so every gate-window price path needs the historical endpoint: added live-vs-historical candlestick routing and the pure `candlesticks_path` helper with tests.
- (verified High) the fillable filter was volume-only yet overclaimed to be the primary calibration population: split into `traded` (volume gate) and `fillable_at` (the entry-time two-sided-quote conjunct), corrected the docstrings, and added tests.
- (verified Medium, fixed) finalized YES/NO markets missing `settlement_ts` were counted as labeled: added a `missing_timeline` bucket and gated `labeled` on `has_timeline`.
- (verified Medium, fixed) fee special-series matching used substring `in` not a prefix, mispricing any ticker containing "INX": switched to `startswith` with the real `KXINX`/`KXNASDAQ100` prefixes, added near-miss tests.
- (fixed) `price_as_of` was fragile to unsorted candles: made order-independent. Unknown `result` strings and empty money strings no longer crash the loader. The mutable fee dict is now an immutable tuple. The cutoff date is converted to a canonical epoch second. Crypto is its own category group (it was folded into financials, erasing a methodology decay axis). Pinned `Candle.ts` as the interval close in code and PRE_REGISTRATION. Added the previously-missing horizon and category coverage.

Remaining Phase 1 items before the unit is fully closed: the end-to-end ingest run that materializes a committed snapshot, and the owed official-fee-PDF visual confirmation (the coefficients drive the kill gate).

### Phase 0: Research and planning (2026-06-15)

Added:
- Literature synthesis [`docs/research/0001-favorite-longshot-bias.md`](docs/research/0001-favorite-longshot-bias.md) and four evidence-base source notes:
  - `flb-empirical-survey.md` (horse racing through prediction markets, including the decisive Kalshi paper).
  - `flb-theory-and-decay.md` (the four theory families and seven testable decay signals).
  - `kalshi-microstructure-api-fees.md` (data model, fee schedule, microstructure, API, survivorship hazards).
  - `calibration-and-validation-stats.md` (calibration measurement, walk-forward, deflated Sharpe, White reality check, capacity).
- [`METHODOLOGY.md`](METHODOLOGY.md): the methodology spine, including the five validity disciplines (lookahead/resolution-timing, train/test leakage, contract-set survivorship, multiple testing, test-set tuning), the calibration and cost models, the strategy variant family, the validation harness, the reuse map, and the kill criterion.
- [`docs/decisions/0001-study-design-and-architecture.md`](docs/decisions/0001-study-design-and-architecture.md): the proposed sibling-package architecture, uv-workspace packaging, the statistics reuse map, the lookahead-safe data layer, and the dual DSR-and-SPA survival requirement, with alternatives.
- [`README.md`](README.md) and [`ROADMAP.md`](ROADMAP.md).

Key research findings:
- The FLB is real and well-identified on Kalshi (Burgi, Deng, Whelan 2026); existence is not in question, exploitability is.
- The exploitable edge sits on the favorite end, captured as a maker, not the longshot end; it is single-digit percent per trade gross and was measured before maker fees existed.
- The bias is a surface over price, time-to-resolution, and category (Le 2026), near-perfect at close; pooling overstates what is tradable.
- Capacity, not signal, is the binding constraint.

Verification owed (carried into Phase 1, per project rule 6):
- The official Kalshi fee PDF is behind an anti-bot wall; the coefficients (0.07 taker, 0.0175 maker, 0.035 INX/NASDAQ100, per-fill round-up) are corroborated across multiple 2026-dated sources but must be visually confirmed before the kill gate fires.
- The Whelan-paper finer magnitudes (the maker-edge and per-trade-variance figures) are directionally confirmed but pending full-text confirmation and re-derivation against our own data pull.

Review: an independent adversarial methodology-and-architecture reviewer pass was run on the Phase 0 deliverables before presentation. The reviewer also verified the reuse claims against the engine code. Six High findings and several Medium/Low findings were raised; all High and the cheap Medium/Low items were addressed in the docs in the same session.

High findings and resolutions:
- Variant family chosen after seeing full-sample calibration (a multiple-testing leak): added a pre-registration step (METHODOLOGY 2.1) that freezes the family and threshold grid from literature priors before any calibration is measured; calibration that informs the family is computed only on an early gate window.
- DSR/SPA trial count N under-counted because stratification multiplies trials: N is now defined as the full Cartesian product times every category and horizon cell searched, recorded per trial in the registry (METHODOLOGY 3.4, ADR Decision 6).
- The `cv.py` embargo is row-adjacency, not event-cluster, so the "thin adapter" reuse claim was wrong: event-aware purge and embargo keyed to `event_ticker` are now scoped as new code (`validation/event_cv.py`), not an adapter (METHODOLOGY 3.6, ADR Decision 3).
- Entry-price and calibration-price lookahead were unguarded: added a `price_as_of(t)` accessor symmetric to the outcome barrier, pinned the entry-time model (fixed lead time before close, first-touch disallowed), and unified the calibration price with the trading price (METHODOLOGY 3.1, 4).
- Fillable-universe selection: the fillable subset is now the primary calibration population, with all-finalized as a descriptive contrast and the gap reported as a selection effect (METHODOLOGY 3.3).
- Kill gate overlapped the validation span and the capacity ceiling was circular: the gate is now computed on an early gate-disjoint window, and the binding significance claim is made at a pre-registered minimum-viable size with the capacity curve as descriptive (METHODOLOGY 3.6, 5.4; ADR Decisions 5 and 7).

Medium/Low items folded in: event-level clustering in the calibration CIs and the Spiegelhalter effective N; an across-bin multiplicity correction for the per-bin binomials; a minimum realized-YES count per bin with a thin-stratum fallback; the `determined`-vs-`settlement_ts` bucketing note; quantified kill-gate thresholds (one-sided 95 percent lower bound, a significant negative calendar slope projecting below break-even within two years); the fee-shape argument made explicitly contingent on PDF confirmation; and the Shin-premium-vs-calibration-convergence horizon confound, discriminated via off-horizon informed-flow proxies.

Reviewer verdict: the Phase 0 design is defensible to a quant interviewer and well above typical work; the must-fix items were corrections to the order of operations and the bookkeeping of degrees of freedom, now applied.

Next: design review by the project owner. Implementation does not start until the design is reviewed.
