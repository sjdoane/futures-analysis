# ADR 0001: Study design and architecture

Status: PROPOSED, awaiting review. No code is written against this ADR yet.

Context: Phase 0 produced the literature synthesis ([`../research/0001-favorite-longshot-bias.md`](../research/0001-favorite-longshot-bias.md)) and the methodology spine ([`../../METHODOLOGY.md`](../../METHODOLOGY.md)). This ADR proposes the engineering design that implements them: where the code lives, how it reuses the equity engine's statistics, the module structure, the data pipeline, the strategy family, and the validation harness. Each decision lists the alternatives considered and the rationale. The decisions are proposals; the review should accept, amend, or reject them before Phase 1.

---

## Decision 1: The study is a research sibling inside the repo, not a feature of the equity engine

The study lives in a self-contained subtree `studies/kalshi-flb/` with its own README, ROADMAP, METHODOLOGY, CHANGELOG, and `docs/` (research and decisions). Its code is a separate Python package `kalshi_flb` that imports the equity engine's statistics layer (`pit_backtest.analytics`, `pit_backtest.validation`) as a library.

Alternatives considered:
- (a) A subpackage `src/pit_backtest/prediction_markets/`. Rejected: the engine's identity and README are explicit that it is a U.S. equity daily-bar backtester, "equity only," "not crypto," a deliberately narrow teaching artifact. Folding a different instrument class into it dilutes that identity and forces the prediction-market code through equity-shaped abstractions it does not fit.
- (b) A separate repository. Rejected: the brief specifies "inside the pit-backtest repo," and the study genuinely reuses the audited statistics layer; a separate repo would either duplicate that code or add a cross-repo dependency.
- (c) The chosen sibling-package model.

Rationale: (c) keeps the shipped equity v1 pristine, gives the study its own context docs as the brief requires, and still reuses the literature-pinned statistics by import. The cost is a second package in the repo, handled in Decision 2.

Consequences: the root README will gain a one-line pointer to the study (a separate, reviewable change, not part of Phase 0). The study's docs are numbered independently (ADRs start at 0001 here, distinct from the engine's 0001-0018).

## Decision 2: Packaging via a uv workspace, code under `studies/kalshi-flb/src/kalshi_flb/`

The repo becomes a uv workspace with two members: the existing `pit-backtest` and a new `kalshi-flb` whose project root is `studies/kalshi-flb/`. The new package declares `pit-backtest` as a workspace dependency so `import pit_backtest.analytics.sharpe` resolves, and adds its own dependencies (an HTTP client for the Kalshi API, and the calibration/stat dependencies).

Alternatives considered:
- (a) Add `studies/kalshi-flb/src` to the existing wheel's packages. Rejected: it would ship prediction-market code inside the equity wheel and couple their dependency sets.
- (b) A path dependency without a workspace. Workable but the uv workspace is the idiomatic uv mechanism for multiple packages in one repo and keeps a single lockfile.
- (c) The chosen workspace model.

Rationale: a workspace keeps the two packages independently buildable and testable, shares one lockfile (reproducibility), and matches the brief's "use uv" requirement. New runtime dependencies introduced by the study (likely `httpx` for the API, `scipy` for isotonic regression and statistical tests, optionally `statsmodels` for lowess) are isolated to the study member and do not touch the engine's carefully pinned dependency set.

Consequences: this is the one change that touches a repo-level file (the root pyproject gains a `[tool.uv.workspace]` table). It is deferred to the start of Phase 1 and called out for explicit approval, because the engine's pyproject is determinism-pinned and any change to it is an explicit event. scipy as a new dependency is noted: the engine deliberately avoids scipy (ADR 0013), so scipy lives only in the study member, and any statistical helper that can reuse the engine's stdlib-only implementations (PSR/DSR) does so rather than pulling a second implementation from scipy.

## Decision 3: Reuse the engine's statistics layer; add only the prediction-market-specific pieces

Reused by import (no reimplementation): `analytics/sharpe.py` (PSR/DSR/MinTRL), `analytics/bootstrap.py` (stationary block bootstrap, Politis-White block length), `validation/cv.py` (purged/walk-forward/CPCV splitters), `validation/trial_registry.py`, `validation/confidence_tier.py`, `analytics/scorecard.py` and the drawdown/concentration/distribution analytics.

Added in `kalshi_flb`:
- `data/`: Kalshi API client, the resolved-contract ingest, the dual-timestamp model, survivorship filters, and a versioned local snapshot (manifest-tracked, gitignored data, mirroring the engine's `data/snapshots` discipline).
- `calibration/`: reliability binning, Wilson intervals, isotonic and lowess maps, Spiegelhalter z-test, Murphy decomposition, per-bin binomial, Hosmer-Lemeshow.
- `cost/`: the per-fill fee model with the dated coefficient table, the empirical spread model, the (1-p) capital accounting, and the capacity caps.
- `strategy/`: the variant family and the maker non-fill model.
- `validation/reality_check.py`: White's reality check, Hansen SPA, Romano-Wolf StepM, and MCS, built on the reused stationary bootstrap.
- `validation/event_cv.py`: event-aware purge and embargo keyed to `event_ticker`, reusing the engine's CPCV path machinery for path generation but NOT its embargo.

Rationale: the statistics that are most error-prone (DSR, the bootstrap) are already implemented and literature-pinned; reusing them is both less work and more defensible than a second implementation. The reality-check family is the one statistical addition, and it sits on top of the existing bootstrap rather than introducing a new resampler.

Consequences (corrected after the Phase 0 review): the engine's `validation/cv.py` embargo is a row-adjacency embargo (it removes a fixed percentage of index-adjacent rows after each test block), which does NOT break the event-identity dependence that matters here (mutually-exclusive sibling markets, and multiple markets on one election or release). Building event-cluster purge and embargo keyed to `event_ticker` is therefore NEW code in `kalshi_flb`, not a thin adapter over the engine splitters. The engine's CPCV path machinery is reused for generating paths, but the grouping logic is ours. If a change to the engine's `validation/cv.py` is ever needed, it is a separate, reviewed PR against the engine, not a silent edit.

## Decision 4: The data layer enforces the lookahead barrier structurally

Every ingested contract carries `close_time` (tradeability cutoff) and `settlement_ts` (outcome-knowledge time). The typed record exposes the outcome only through an accessor that requires a reference time at or after `settlement_ts`, so a caller cannot read the label at a decision time before settlement without an explicit, logged override. Only `finalized` markets with `result in {yes, no}` become labeled observations; `void`, never-traded, and non-finalized markets are partitioned into a survivorship audit artifact with counts.

Alternatives considered:
- (a) Filter in analysis code by convention. Rejected: this is exactly the by-convention lookahead protection the engine's research notes criticize; it relies on a diligent caller.
- (b) The chosen structural barrier at the data type.

Rationale: matches the engine's structural-protection-at-the-boundary pillar. The barrier is testable (section 3.1 of METHODOLOGY) and makes the common leakage patterns hard to commit by accident.

Consequences: the ingest must route old markets through the `/historical/*` endpoints (the live endpoints cover only about three months), keyed off `GET /historical/cutoff`. The loader records dropped-row counts per filter as a committed audit artifact.

## Decision 5: Calibration measurement is frozen, gate-windowed, and computed on the fillable universe

The calibration phase (Phase 2) produces the reliability diagrams, the formal tests, and the per-bucket mispricing within category and horizon, and that output is the kill-gate input. The strategy phase (Phase 3) consumes the measured calibration; it does not re-open the measurement to improve a trading result. Two corrections from the Phase 0 review: (i) the calibration that informs the family and the gate is computed only on an EARLY GATE WINDOW, and Phases 3 to 4 validate on a later, gate-disjoint span, so the gate (itself a selection event) does not contaminate validation; (ii) the PRIMARY calibration population is the FILLABLE universe (contracts passing the volume and depth filters the strategy requires), with all-finalized calibration reported only as a descriptive contrast, because the headline bias and the tradable bias are otherwise measured on different populations.

Rationale: enforces "backtesting is hypothesis testing, not search," and prevents the gate decision from inflating the downstream Sharpe. The trading rule is downstream of a measured fact on a held-out window.

Consequences: Phase 2 is a hard checkpoint with a stop/continue decision on the gate window, reflected in the ROADMAP. Proceeding past the gate is recorded as a selection in the confidence tier.

## Decision 6: The variant family and threshold grid are pre-registered from literature priors, and N is counted across strata

The family in METHODOLOGY section 6 (side x price-band threshold x fill assumption x sizing, conditioned on category and horizon) is pre-registered from literature priors BEFORE any calibration is measured, not chosen after seeing our own reliability diagram. The count N for the multiple-testing correction is the full Cartesian product MULTIPLIED by every category and horizon cell the strategy is selected within, recorded per trial in `validation/trial_registry.py`.

Alternatives considered:
- (a) Search thresholds freely and report the best. Rejected: the data-snooping failure the whole validation layer exists to prevent.
- (b) Declare the grid after Phase 2 calibration. Rejected by the Phase 0 review: choosing thresholds after seeing the full-sample band localization makes the family a post-hoc function of the test outcomes, and DSR with a small declared N does not price the degrees of freedom an analyst spends eyeballing the curve.
- (c) The chosen pre-registration from literature priors, with N counted across strata.

Rationale: the literature already says where to look (favorites at and above 0.50, makers), so the thresholds are priors, not discoveries. Counting N across strata makes both the DSR and the SPA honest about the real search effort; conditioning the family on a stratum multiplies N.

Consequences: the trial registry records each variant-by-stratum combination against a (dataset fingerprint, variant spec) key; the confidence tier downgrades if the family changes after out-of-sample exposure. The correlated, nested thresholds mean DSR (which assumes independence) is one of two corrections, with the bootstrap SPA capturing the correlation.

## Decision 7: Costs and capacity are applied before any edge is claimed; the binding claim is at a pre-registered size

Every net-of-cost return is computed with the per-fill fee, the empirical spread, the (1-p) capital accounting, and a position sized within `min(depth cap, volume cap, position limit)`. The capacity curve (net Sharpe versus deployed capital) is reported as a DESCRIPTIVE artifact, but the binding significance claim is made at a PRE-REGISTERED minimum-viable size, not at a capacity ceiling reverse-engineered to pass the threshold (certifying significance at the size chosen to pass the test is circular, per the Phase 0 review).

Rationale: the literature is unanimous that capacity, not signal, is the binding constraint on this trade; a return number at infinitesimal size would be misleading, and a ceiling tuned to the threshold is not an independent significance statement.

Consequences: the maker variant carries a modeled non-fill probability (a maker order fills only on trade-through), so maker results are not free execution at the maker price. The fee coefficients carry the Phase 1 visual-confirmation prerequisite before the kill gate, and the fee-shape argument (small at the extremes) is explicitly contingent on the confirmed functional form.

## Decision 8: The kill criterion and the dual survival requirement are fixed now

Kill at the Phase 2 checkpoint if, within category and tradeable horizon, the net-of-cost favorite-end edge has a lower confidence bound at or below zero, or shows a strongly negative calendar trend projecting below break-even, or is realizable only below the minimum viable per-market size (METHODOLOGY section 10). If it proceeds, the final bar is survival of both the DSR and Hansen SPA at the capacity-constrained size.

Rationale: the kill-early discipline requires the criterion upfront, not after a disappointing result. The dual survival requirement (analytic DSR plus bootstrap SPA) guards against either correction's blind spot.

Consequences: a null result reached at the Phase 2 gate is a complete, reportable deliverable, not a failure.

---

## Summary of what this ADR commits to, pending review

- A sibling package `kalshi_flb` under `studies/kalshi-flb/`, wired via a uv workspace, reusing the engine's statistics by import.
- A structurally lookahead-safe (label AND price-as-of), survivorship-audited Kalshi data layer, with the fillable universe as the primary calibration population.
- A pre-registered variant family and threshold grid from literature priors; calibration measured on an early gate window and frozen before strategy; a kill gate at that boundary, disjoint from the validation span.
- DSR plus reality check / SPA over the family, with N counted across category and horizon strata; event-aware purge and embargo as new code, not a thin adapter over the engine's row-adjacency embargo.
- Costs and capacity applied before any edge claim; the capacity curve descriptive, the binding claim at a pre-registered minimum-viable size.

The one repo-level change (the uv workspace table in the root pyproject, and a possible new scipy dependency confined to the study member) is deferred to Phase 1 and flagged for explicit approval, because the engine's pyproject is determinism-pinned.
