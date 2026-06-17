# METHODOLOGY

The methodological spine of the Kalshi favorite-longshot-bias study, and the eventual spine of the report. Every methodological decision and its justification lives here. If a decision changes, this document changes in the same commit.

Status: Phase 0, complete and revised after an independent adversarial review (findings and resolutions recorded in [`CHANGELOG.md`](CHANGELOG.md)). Awaiting design review by the project owner. No implementation code exists yet.

---

## 1. The question, and the stance

One question: is the favorite-longshot bias (FLB) in Kalshi prediction markets exploitable after realistic transaction costs and capacity limits?

The stance is deliberately adversarial toward our own result. The literature (synthesized in [`docs/research/0001-favorite-longshot-bias.md`](docs/research/0001-favorite-longshot-bias.md)) already establishes that the bias EXISTS on Kalshi (Burgi, Deng, Whelan 2026). What is open is whether the edge survives the current fee schedule, realistic fills, capacity limits, and a multiple-testing correction. The honest prior is that it is small, capacity-bound, concentrated on the favorite end as a maker, and possibly either decaying or a compensated adverse-selection premium rather than a free lunch.

Therefore: a well-reasoned null result is a success and an overfit high-Sharpe backtest is a failure. We optimize for defensibility under expert questioning, not for a large return number. The single most valuable property of the project is intellectual honesty about where the edge is real and where it weakens.

## 2. What we measure, and in what order

The order is load-bearing. The strategy variant family is pre-registered from literature priors first (section 2.1), then calibration is measured, then the kill gate, then exploitation, then validation. Calibration measurement is downstream of a frozen variant family, not the source of it, so the trading design is never a post-hoc function of the test outcomes.

1. Pre-register the strategy variant family and the price-band threshold grid from literature priors, before any data is seen (section 2.1, section 6).
2. Ingest resolved Kalshi contracts at scale into a documented, lookahead-safe data layer (Phase 1).
3. Measure calibration on an early gate window: predicted price versus realized YES frequency, binned, with confidence intervals and formal tests, stratified by category and time-to-resolution (Phase 2).
4. Quantify the FLB specifically on the gate window: where, how large, with what uncertainty, and whether it is decaying. This is the KILL GATE.
5. Construct the pre-registered strategy and fit its calibration map walk-forward on the post-gate span (Phase 3).
6. Validate honestly on the post-gate span: strict walk-forward, explicit costs, capacity analysis, deflated Sharpe, White's reality check and Hansen's SPA over the declared variant family (Phase 4).
7. Write the report, including why the bias exists structurally and under what conditions it should decay (Phase 5).

### 2.1 Pre-registration

Before any calibration is measured, the variant family (section 6), the price-band threshold grid, the side and sizing choices, the category and horizon strata, the entry-time model (section 3.1), the price-sampling rule (section 4), the per-bin minimum counts, and the kill-gate thresholds (section 10) are written down and committed in [`PRE_REGISTRATION.md`](PRE_REGISTRATION.md), dated and frozen. That document is the pre-registration. It exists because the literature already tells us where to look (favorites at and above 0.50, captured as a maker), so the thresholds come from priors, not from eyeballing our own reliability diagram. Pre-registration is what makes the multiple-testing count N (section 3.4) honest: N is the size of the pre-declared search, not a number chosen after seeing which variant won.

## 3. The five validity disciplines

These are the errors that invalidate the whole study. Each is restated for the prediction-market setting, with the structural defense and the test that guards it.

### 3.1 No lookahead bias: resolution timing AND entry-price as-of

A Kalshi contract has times a naive pipeline conflates, and the lookahead surface is both the outcome label and the price you assume you transacted at.

Times:
- `close_time`: trading stops. The latest moment a position could have been entered.
- `determined`: the outcome becomes known (before settlement).
- `settlement_ts`: the outcome is final. Between `close_time` and `settlement_ts` there is a determination window of hours, occasionally over a day, during which `result` may be provisional and a `disputed` outcome can later be `amended`.

The label defense is a dual-timestamp barrier, directly analogous to a period-end versus available-date dual-timestamp barrier (the no-lookahead model used in event-driven backtests): any outcome label is stamped at `settlement_ts` and is never consulted before it. We gate the label on `settlement_ts` rather than the earlier `determined` time as the conservative (later is safer) no-peek boundary; any calendar-trend or decay bucket states explicitly which timestamp defines the bucket. Only `finalized` markets with a non-void `result` are labeled observations.

The price-as-of defense is symmetric and is the more important one for a price-based strategy. The dominant lookahead trap is not the label, it is choosing a favorable transaction price by scanning the price path. The data record exposes prices only through a `price_as_of(t)` accessor that returns the prevailing best quote at or before a reference time t, so no price after the modeled decision time can enter a feature or an entry. First-touch-of-threshold entry is disallowed, because selecting the first time a path crossed a threshold invites picking the favorable touch.

The entry-time model is pinned, not left open: an entry is the prevailing best quote read via `price_as_of(t)` at a fixed lead time before `close_time`, and the position is held to `settlement_ts`. The lead time is one of the declared horizon strata (section 6), so horizon exposure is an explicit, pre-registered choice rather than a path artifact.

Guard tests: a contract whose `settlement_ts` is after a candidate decision time asserts the outcome is not visible at decision time; flipping a `disputed` outcome to `amended` after a snapshot does not change a label stamped at the original determination; and `price_as_of(t)` never returns a quote timestamped after t (including no settlement-window prints).

### 3.2 No train/test leakage: the calibration map and the variant family are both out-of-sample

Two leaks, not one.

The map leak: fitting the calibration map (the isotonic or lowess curve mapping price to realized YES rate) on the full sample and then trading on it uses test-period outcomes to build the map that trades the test period. Defense: the calibration map and every strategy threshold are estimated on a training window strictly prior to the test window and applied unchanged; re-fitting happens only as the walk-forward boundary advances, on data strictly prior to each test window; the split is on `settlement_ts` with event-aware purge and embargo (section 3.6).

The family leak (the subtle one): if the price-band thresholds and the decision to scope to favorites are chosen after seeing the full-sample reliability diagram, the family is a post-hoc function of the test outcomes even though the map is fit train-only. Defense: the family and the threshold grid are pre-registered from literature priors before any calibration is measured (section 2.1), and the calibration measurement that localizes the FLB band is computed only on the early gate window (section 3.6), never on the post-gate span used for validation.

Guard tests: a leakage test fits the map on the full sample and on a train-only split and asserts the train-only out-of-sample return is materially lower on a synthetic dataset with a known fully-in-sample-fitted edge; a second injects a future-only signal and asserts the walk-forward harness cannot see it.

### 3.3 No survivorship or selection bias in the contract set

The naive `GET /markets` pull is not a census, and there are two distinct selection problems.

Census hazards (detailed in [`docs/research/sources/kalshi-microstructure-api-fees.md`](docs/research/sources/kalshi-microstructure-api-fees.md) section 6): live endpoints cover only about three months, so older resolved markets live only on `/historical/*`; `void` markets are not 0/1 outcomes; never-traded and zero-volume markets have no realizable price path; the category mix expanded over time so the universe is non-stationary and back-loaded. Defense: route by age off `GET /historical/cutoff`; keep only `finalized` markets with `result in {yes, no}`; carry `void` and never-traded counts in a committed survivorship audit artifact; define the sample window deliberately and report counts dropped per filter; log any coverage cap, never truncate silently.

The fillable-universe selection (the one a calibration study usually misses): a strategy can only be filled where there was liquidity, and the liquid subset is endogenously where price discovery happened and the FLB is smaller. Measuring the headline FLB on all finalized markets and then claiming exploitability on the liquid subset compares two different populations. Defense: the PRIMARY calibration population is the fillable universe (passing the volume and depth filters that the strategy itself requires). The all-finalized calibration is reported only as a descriptive contrast, and the gap between the two is stated as a selection effect, not hidden.

Guard test: the dropped-row counts plus kept rows equal the pulled rows; no kept row has `result = void` or `status != finalized`.

### 3.4 Multiple testing: an honestly counted, declared family

Any FLB strategy is one of a family, and the count N that drives the correction must reflect the true search, including stratification.

N is the full Cartesian product of the declared family: side x price-band threshold x fill assumption x sizing, MULTIPLIED by every category and time-to-resolution cell the strategy is conditioned on or selected within. Conditioning the family on a stratum multiplies N; a per-category, per-horizon decay analysis that also selects the strategy per cell searches the grid once per cell, and N counts every cell. Each variant-by-stratum combination is recorded as a trial in `validation/trial_registry.py` against a (dataset fingerprint, variant spec) key, so N cannot be quietly set to the small base-grid count.

Two complementary corrections, and the edge must survive both, both computed on the same fully-counted family:
- Deflated Sharpe Ratio (Bailey-Lopez de Prado 2014), via `analytics/sharpe.py`. N as above; V[SR_n] the realized cross-sectional variance of the trial Sharpes. The variants are correlated (nested thresholds), which the analytic DSR does not model, so DSR is reported as one of two corrections, not the sole arbiter.
- White's reality check (White 2000) and Hansen's SPA (Hansen 2005) over the full declared family, using the stationary block bootstrap and the Politis-White block-length selector in `analytics/bootstrap.py`. SPA is primary (studentized, robust to poor-variant inclusion); the reality check is the conservative cross-check; the bootstrap captures the cross-variant correlation the DSR ignores. The variant count m the bootstrap ranges over includes the strata, exactly as N does. Romano-Wolf StepM or the Model Confidence Set reports which specific variants survive.

A bare raw Sharpe without a DSR is a reporting error, per the engine's scorecard discipline.

### 3.5 No test-set parameter tuning

Every specification (price-band thresholds, the maker/taker assumption, the category and horizon strata, the capacity caps, the bin counts, the kill-gate thresholds) is fixed in the pre-registration commit (section 2.1) before the out-of-sample windows are scored, and is not adjusted to improve an out-of-sample number. The walk-forward re-fits only the calibration map and the data-driven pieces (the empirically estimated spread), on prior data only. The confidence tier (`validation/confidence_tier.py`) downgrades if any specification changes after out-of-sample exposure, and the trial registry records the sequence so an auditor can verify the order of operations.

### 3.6 Event-cluster purge and embargo, and the gate/validation split

Two cross-cutting defenses that the High-priority review surfaced.

Event-cluster dependence: mutually-exclusive multi-outcome events mean sibling markets are mechanically dependent (exactly one resolves YES), and markets on one election or release are correlated even when they resolve at different times. The engine's `validation/cv.py` embargo is a row-adjacency embargo (it removes a fixed percentage of index-adjacent rows after the test block), which does NOT break event-identity dependence. We therefore implement event-aware purge and embargo in `kalshi_flb`, keyed to `event_ticker` and shared resolution drivers, purging whole clusters rather than adjacent rows. The engine's CPCV path machinery is reused for path generation, but the grouping logic is new code, not a thin adapter over the row-adjacency embargo.

The gate/validation split: the Phase 2 kill gate is itself a selection event (we only proceed on data where the edge looked real), which conditions the downstream Sharpe upward. To keep the gate from contaminating validation, the kill gate is computed on an early gate window and Phases 3 to 4 validate on a later, gate-disjoint span. Proceeding past the gate is recorded as a selection in the confidence tier, since the DSR's N does not price the gate decision itself.

## 4. Calibration measurement

Calibration is the core measurement and the kill-gate input. Methods and citations are in [`docs/research/sources/calibration-and-validation-stats.md`](docs/research/sources/calibration-and-validation-stats.md). It is computed on the fillable universe (section 3.3) and on the gate window (section 3.6) for any number that feeds the family or the gate.

- Price-sampling rule: the single price p used for both calibration and trading is the prevailing best quote read via `price_as_of(t)` at the pre-registered entry lead time (section 3.1). Calibration and the strategy therefore measure the same object; we do not calibrate on one price summary (say, last trade) and trade at another.
- Reliability diagram with equal-count (quantile) bins as primary, equal-width as a cross-check, at bin counts B in {10, 15, 20}. Because the price distribution is bimodal (most mass below 10c or above 90c) and stratifying by category and horizon thins each cell, every bin must clear a minimum realized-YES count; a stratum that cannot support the bin grid is reported as underpowered and falls back to the binning-free diagnostics (the Spiegelhalter z and the isotonic fit) rather than forcing empty bins.
- Wilson score confidence intervals on every bin's observed YES frequency, drawn as error bars. Wald is banned (longshot bins have extreme p and small YES counts, exactly where Wald degenerates). Clopper-Pearson is reported alongside for the most extreme longshot bins. The intervals and the per-bin binomial tests are clustered at the event level, because mutually-exclusive sibling markets are not independent draws; the effective N is reduced for clustering and the report says so.
- Nonparametric maps: isotonic regression (monotone, the trading map) and lowess (smooth, assumption-light, overlaid so a non-monotone kink is visible).
- Formal tests: the Spiegelhalter z-test is the primary global calibration test (no binning, so it sidesteps the bin-count critique), computed on an event-clustering-reduced effective N. The Murphy decomposition (reliability, resolution, uncertainty) and the Brier score quantify calibration error and discrimination. Per-bin binomial tests localize the FLB band, with an across-bin multiplicity correction (Holm or Benjamini-Hochberg over the bins) so a sweep of bins does not manufacture spurious bands. For an event-clustered bin the exact binomial is undefined at the fractional effective N, so the localizer uses a cluster-aware proportion score test on that effective N (consistent with the bin's clustered Wilson error bars), falling back to the exact binomial on an unclustered integer count. Hosmer-Lemeshow at G in {10, 20} is a subordinate, traditional cross-check only, because it is bin-count dependent.
- The kill-gate edge bound (section 10) is a ONE-sided 95 percent lower confidence bound; the calibration code exposes the one-sided lower bounds (Wilson, cluster-robust mean, cluster bootstrap) explicitly, separate from the two-sided diagram intervals, so the gate cannot be accidentally scored against the two-sided z.
- Stratification is mandatory: the bias is a surface over price, time-to-resolution, and category (Le 2026). Calibration is reported within category and within time-to-resolution band, not pooled. A pooled number is reported only as a headline with the explicit caveat that it averages heterogeneous regimes.

## 5. Cost and capacity model

No edge is claimed before costs are modeled. The cost model has three independent components plus capacity.

### 5.1 Fees
Per-fill fee: `fee = round_up_to_cent( k * C_fill * P * (1 - P) )`. The schedule is CONFIRMED from the official Kalshi fee PDF (effective Feb 5, 2026; transcribed in `reference/fee-schedule-2026-02-05.md`, encoded in `fee_schedule.py`). The round-up is per fill, not per order, so the cost model takes a fill-count assumption, not just a notional; the 1-cent floor dominates small trades. The coefficient `k` is driven by the dated, versioned per-series table with its effective date stamped, never an average.

The single most consequential structural fact: the maker fee is the EXCEPTION, not the rule. Taker is `k = 0.07` general (`0.035` for the index series; `0` for the listed no-fee series). Maker is `k = 0` (FREE) on standard/unlisted markets, `0.0175` only on the ~70 listed maker-fee series, and `0.00875` on KXINXY/KXNASDAQ100Y. Because the exploitable edge is favorite-end and captured as a maker, the maker side being free on the long tail is load-bearing: it means the earlier concern that the post-2025 maker fee closes the exploitable corner holds only on the marquee series, not the long tail. The report must price each series with its actual rule, and the central tension becomes capacity versus edge: the long tail has the largest bias and a free maker side but the thinnest books; the marquee series have a maker fee but more liquidity.

### 5.2 Spread and slippage
The bid-ask spread is a separate, empirically estimated cost derived from the contract's `yes_bid` / `yes_ask` (or candlestick bid/ask), never a constant. Spreads are tight on marquee series and wide or one-sided on the thin long tail, exactly where a naive backtest overstates fillability. A taker pays the spread to cross; a maker earns it but risks non-execution (section 6). Market impact beyond the top of book uses the square-root form for any size that walks the book.

### 5.3 The (1-p) capital cost
On a $1-settled binary, fading an overpriced longshot priced p means taking the favorite side at cost (1-p), risking the full (1-p). The expected edge per dollar of capital is therefore small precisely where the percentage mispricing is largest. Returns are computed per dollar of capital committed, so this asymmetry is explicit and not hidden by a notional-based return.

### 5.4 Capacity
The binding per-contract cap is `min(depth cap, volume cap, position limit)`: a fraction phi of displayed depth at the target price, a participation fraction of average daily volume, and Kalshi's per-series position limit. Every reported net-of-cost result is sized within this cap. The capacity curve (net Sharpe as a function of deployed capital) is reported as a DESCRIPTIVE artifact. The binding significance claim is made at a pre-registered minimum-viable capital size, not at the capacity ceiling reverse-engineered to pass the threshold, because certifying significance at the size chosen to pass the test is circular.

## 6. The strategy and the declared variant family

The brief asks for the simplest strategy that exploits the measured bias. From literature priors, the simplest credible strategy is a maker buy of favorites above a price threshold, within a category and horizon band, entered via `price_as_of(t)` at the pre-registered lead time and held to settlement, sized within capacity. The longshot fade is included for completeness even though theory and the (1-p) cost predict it is the weaker side.

The full variant family is pre-registered and frozen before any calibration is measured (section 2.1), and its count (including strata, section 3.4) is N:
- Side: buy-favorite (maker), fade-longshot (the favorite-side complement), both.
- Price-band thresholds (from priors, not from our reliability diagram): favorites above {0.80, 0.85, 0.90}; longshots below {0.05, 0.10, 0.15}.
- Fill assumption: maker (resting limit, with a modeled non-fill probability) and taker (crosses the spread), reported separately.
- Sizing: flat, fractional-Kelly, edge-proportional.
- Strata the family is conditioned on: category and time-to-resolution band. Conditioning on a stratum multiplies the trial count N.

The maker non-fill model is explicit: a resting maker order at the favorite extreme is filled only if the market trades through it, so the strategy carries a fill-probability haircut estimated from the data rather than assuming free execution at the maker price. This is the difference between the maker and taker realized returns in the Kalshi data and must not be assumed away.

## 7. Validation harness

- Strict walk-forward on `settlement_ts`, on the post-gate span (section 3.6): anchored (expanding) windows as primary, rolling windows as a stability check. Event-aware purge removes training clusters whose resolution span overlaps the test window; event-aware embargo excludes a buffer keyed to `event_ticker`, not row adjacency (section 3.6). CPCV path machinery from `validation/cv.py` is reused for path generation.
- Per-variant net-of-cost per-period return series on the out-of-sample paths, sized within capacity, with the binding claim at the pre-registered minimum-viable size.
- Single-strategy honesty on the chosen variant: DSR, PSR, MinTRL via `analytics/sharpe.py`, with the LdP chapter 14 scorecard (`analytics/scorecard.py`) for drawdown, concentration, and per-period decomposition.
- Family-level data-snooping control: Hansen SPA (primary) and White reality check (cross-check) over the full declared family with strata, stationary bootstrap with Politis-White block length; Romano-Wolf StepM or MCS for which variants survive.
- The dual survival requirement: an FLB edge is credited only if it survives both DSR and SPA at the pre-registered minimum-viable size, with calibration miscalibration independently confirmed by the Spiegelhalter test in Phase 2, and with the gate-decision selection recorded in the confidence tier.

## 8. Why the bias exists, and when it decays

The report's structural section is grounded in the four theory families (theory note section 1-4) and made testable by seven decay signals computed in our own data (theory note section 5 and "Design implications"):
1. calendar-time trend in per-bucket mispricing (the McLean-Pontiff decay signature),
2. liquidity dependence (volume, spread, depth),
3. category dependence (politics vs sports vs weather vs crypto),
4. horizon dependence (long-horizon bias resolving toward close),
5. price-extreme concentration and survival of the per-bucket fee and (1-p) cost,
6. trade-size and participant-mix dependence,
7. maker-vs-taker realizability.

These also discriminate the central interpretive question: a belief-side, decaying mispricing (negative calendar trend, retail-concentrated) versus a Shin-style adverse-selection premium (returns deteriorate around informed flow). One confound must be handled explicitly: the Shin-premium decay and the benign calibration-convergence decay (Le 2026, the bias resolving toward close for non-adversarial reasons) are confounded along the horizon axis. They are discriminated by holding horizon fixed and varying informed-flow proxies independently (trade size, category information-richness), not by reading the horizon trend alone. The report states which reading the data supports rather than assuming a free lunch.

## 9. Reuse of the pit-backtest infrastructure

This study is a research sibling of the equity engine and reuses its audited statistics layer rather than reimplementing it. What we reuse:
- `analytics/sharpe.py`: PSR, DSR, MinTRL (literature-pinned, ADR 0013; the DSR uses the Wald-form variance with SR_hat in the denominator, the convention we adopt).
- `analytics/bootstrap.py`: stationary block bootstrap and Politis-White block-length selector (the resampling engine for the reality check and SPA).
- `validation/cv.py`: the CPCV path machinery and the purged-split scaffolding. The row-adjacency embargo is NOT sufficient for event clusters; event-aware purge and embargo are added in `kalshi_flb` (section 3.6).
- `validation/trial_registry.py` and `validation/confidence_tier.py`: the multiple-testing N and the result confidence tier. The registry's effective-N is the declared count (PCA effective-N is not implemented in the engine), so N is the pre-registered, fully-counted family size (section 3.4).
- `analytics/scorecard.py`, `analytics/drawdown.py`, `analytics/concentration.py`, `analytics/distribution.py`: the scorecard and tail/concentration analytics.

Wiring: the two analytics modules actually used (`sharpe`, `bootstrap`) are pure standard library, so they are VENDORED verbatim with provenance (`calibration/_engine_sharpe.py`, `calibration/_engine_bootstrap.py`) and the reuse goes through one seam (`calibration/analytics_reuse.py`). The study therefore has NO dependency on the engine package and stands alone (its only analysis dependencies are numpy and scipy). A reuse test pins the canonical Bailey and Lopez de Prado DSR example so an accidental edit to the vendored code fails in this study; to refresh the vendored copies, recopy from the engine and re-run that test.

What we add (prediction-market specific, not in the engine):
- A Kalshi data layer (ingest, dual-timestamp and price-as-of barrier, survivorship filters, fillable-universe selection).
- Calibration measurement (reliability, event-clustered Wilson intervals, isotonic/lowess, Spiegelhalter, Murphy).
- A Kalshi cost model (per-fill fee, empirical spread, (1-p) capital, capacity).
- Event-aware purge/embargo and White's reality check / Hansen SPA / Romano-Wolf / MCS on top of the existing bootstrap.

The equity engine itself (bar loop, corporate actions, Sharadar adapters) is NOT reused: prediction-market binary contracts are a different instrument. The placement and packaging of the new code is the subject of [`docs/decisions/0001-study-design-and-architecture.md`](docs/decisions/0001-study-design-and-architecture.md).

## 10. Kill criterion

Per the kill-early discipline, the kill criterion is fixed in the pre-registration commit and evaluated at the Phase 2 checkpoint on the gate window (end of calibration measurement, before building the exploitation and validation harness).

Kill if any of the following holds, within category and within a tradeable time-to-resolution band, computed on the fillable universe:
1. The measured favorite-end edge, net of the current per-bucket taker and maker fee and the modeled spread and (1-p) capital cost, has a one-sided 95 percent lower confidence bound (event-clustered Wilson or bootstrap) at or below zero. That is, the raw bias net of the cost floor is already inside the noise.
2. The bias shows a calendar-time trend whose slope is negative and statistically significant at the 5 percent level over the gate window and which projects the net edge below break-even within a two-year deployable horizon.
3. The realizable edge exists only in contracts too thin to absorb the pre-registered minimum-viable per-market position (the capacity ceiling is below that size).

Any one is sufficient to recommend killing at the research stage rather than shipping then failing. If the bias clears all three, the study proceeds to Phases 3 and 4, where the DSR-and-SPA dual survival requirement at the minimum-viable size is the final bar. The kill recommendation will be stated plainly and not soft-pedaled.

## 11. Limitations and assumptions, stated plainly

- The study uses public market-data endpoints. It does not have private order-by-order fill data, so maker fill probability and realized slippage are estimated from public order book and candlestick data, not measured from our own fills. This is a modeled, not observed, quantity, and the report says so.
- Resolution outcomes are taken as Kalshi reports them at `finalized`. Disputed-then-amended cases are handled by using only finalized outcomes, but a small residual of late amendments after a snapshot is possible and is reported as a known limitation.
- The sample is non-stationary and back-loaded; pre-2023 data is thin and category-skewed. The sample window is chosen deliberately and conclusions are conditioned on it.
- Several load-bearing numbers (the Whelan magnitudes, the fee coefficients) were corroborated from secondary sources during Phase 0 and must be confirmed in-document and in-data in Phase 1. They are flagged at every point of use.
- The result is about Kalshi over the studied window. The IEM null and the venue-structure evidence caution against generalizing to other prediction markets or to future Kalshi after further maturation.

## 12. Open questions for the design review

Resolved by the project owner (2026-06-15):
- Scope is GENERAL: all categories, and both sides of the variant family (buy-favorite and fade-longshot). No narrowing to a single category or side. Recorded in PRE_REGISTRATION sections 1, 4, 5 and the amendment log.
- Data source: the free API historical endpoints (`api.elections.kalshi.com`); no commercial dataset.
- Fee schedule: confirmed from the official PDF (section 5.1); no longer an open item.

Items still open for discussion:
- The exact gate-window boundary (how much of the early sample is spent on the kill gate versus reserved for validation).
- The entry lead time grid for the horizon strata (which lead times to pre-register).
- Maker fill-probability model: a simple trade-through rule versus a queue-position model.

## 13. Reading order

1. [`README.md`](README.md), what the project is and its current state.
2. [`docs/research/0001-favorite-longshot-bias.md`](docs/research/0001-favorite-longshot-bias.md), the literature synthesis, then its four source notes.
3. This document, the measurement and validation design.
4. [`docs/decisions/0001-study-design-and-architecture.md`](docs/decisions/0001-study-design-and-architecture.md), the proposed code architecture and the alternatives considered.
5. [`ROADMAP.md`](ROADMAP.md), the phases, the kill gate, and the per-phase review discipline.
