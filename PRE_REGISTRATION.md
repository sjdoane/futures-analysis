# PRE-REGISTRATION

Frozen analysis plan for the Kalshi favorite-longshot-bias study. Dated 2026-06-15, committed before any calibration or strategy result is computed. This document exists to make the multiple-testing count N honest (METHODOLOGY section 2.1 and 3.4): the variant family, thresholds, strata, and gate thresholds below are chosen from the literature priors in [`docs/research/0001-favorite-longshot-bias.md`](docs/research/0001-favorite-longshot-bias.md), NOT from our own reliability diagram. Any change after data is measured downgrades the result confidence tier and is recorded as an amendment with its date and reason.

This is a plan, not a result. It is frozen at the level of decisions that, if made after seeing outcomes, would constitute data snooping. Quantities that are legitimately data-driven and fit out-of-sample (the calibration map, the empirically estimated spread, the realized fill probability) are NOT frozen here; they are fit on training data only at each walk-forward step.

## 1. Sample and the gate/validation split

- Universe: all Kalshi binary markets (`market_type = binary`), all categories. Scalar/range markets and multivariate auto-generated collections that never traded are excluded by the survivorship filters (section 6), not by category.
- Sample window: markets with `settlement_ts` in [2023-01-01, 2026-05-31]. Pre-2023 is excluded as thin and category-skewed (microstructure note section 6).
- Gate window (kill-gate and family-informing measurement only): `settlement_ts` in [2023-01-01, 2024-12-31].
- Validation window (walk-forward, reality check, SPA, all out-of-sample claims): `settlement_ts` in [2025-01-01, 2026-05-31]. The validation window is strictly disjoint from the gate window so the gate decision does not contaminate validation (METHODOLOGY 3.6).
- The split is by `settlement_ts`, the outcome-knowledge time.

## 2. The entry-time model and the price-sampling rule (frozen)

- A position is entered at the prevailing best quote read via `price_as_of(t)` at a fixed lead time before `close_time`, and held to `settlement_ts`. First-touch-of-threshold entry is disallowed.
- `price_as_of(t)` returns the mid of `yes_bid_dollars` and `yes_ask_dollars` from the 1-hour candlestick whose interval CLOSE is the latest at or before t (the candlestick endpoint, NOT the market object's terminal price fields, which are post-close). Each candle's timestamp is the interval END, so a candle is used only when its interval closed at or before t; a candle whose interval straddles t (opens before, closes after) is never used. If no two-sided quote exists at t, the contract is not entered (it is unfillable at that time) and is recorded in the unfillable count.
- The single price p used for calibration is the SAME `price_as_of(t)` value at the SAME lead time, so calibration and trading measure the same object (METHODOLOGY section 4).

## 3. Time-to-resolution (horizon) strata (frozen)

The lead time before close defines the horizon band. Frozen bands:
- H1: lead time in (0, 1 hour]
- H2: (1 hour, 1 day]
- H3: (1 day, 1 week]
- H4: (1 week, 1 month]
- H5: more than 1 month

Representative entry lead per band (frozen 2026-06-16, before any gate is scored; see the amendment log). One round value safely interior to each band, so the realized band assignment from `band_for_lead_time` is unambiguous and the entry is a constant per (contract, band), not a path artifact:
- H1: 30 minutes
- H2: 6 hours
- H3: 3 days (the densest band; the primary first-pass lead for the headline hypothesis)
- H4: 14 days
- H5: 45 days (audited for candle-coverage: a None price at this lead is split into a data-coverage gap versus a genuine one-sided book, so the H5 horizon and liquidity signals are not contaminated by missing history)

A contract enters the panel once per band whose representative lead it can support (a two-sided quote exists at `close_time - lead`); the unit of observation is the (contract, lead) pair.

## 4. Category strata (frozen)

The Kalshi `category` field (from the series/event), grouped into: Politics, Economics, Financials, Crypto, Sports, Weather, Entertainment, Other. Crypto is kept distinct from Financials because METHODOLOGY section 8 treats crypto as its own category-dependence decay axis. The mapping from raw category strings to these eight groups is frozen in the data layer and reported; the raw label set is confirmed against a live category pull before Phase 2.

## 5. The strategy variant family (frozen) and the trial count N

Base grid:
- Side (3): buy-favorite (maker side of the favorite), fade-longshot (the favorite-side complement of an overpriced longshot), both.
- Price-band threshold (6): favorites priced at or above {0.80, 0.85, 0.90}; longshots priced at or below {0.05, 0.10, 0.15}.
- Fill assumption (2): maker (resting limit, modeled non-fill probability) and taker (crosses the spread).
- Sizing (3): flat, half-Kelly, edge-proportional.

A "variant" is a (side, applicable-threshold, fill, sizing) tuple. The buy-favorite and fade-longshot sides each use the three thresholds on their own end; "both" combines them. Enumerated base variants: the count is fixed in the trial registry at implementation and reported; it is the literal cardinality of the declared grid, not a number chosen later.

Stratification multiplies the trial count. If the strategy is selected or evaluated per category and per horizon, N for the deflated Sharpe and the m for the reality check / SPA is the base-grid cardinality multiplied by the number of (category, horizon) cells searched. Every variant-by-cell combination is recorded as a trial in `validation/trial_registry.py`. The headline strategy is reported with this fully-counted N, not the base-grid count.

Primary pre-registered hypothesis (the literature's strongest prior): buy-favorite, maker fill, threshold 0.85, held to settlement, evaluated within category and horizon. This is named in advance as the primary so a single result can be reported without selection even before the family-wide correction.

## 6. Survivorship and fillable-universe filters (frozen)

- Keep only markets with `status = finalized` and `result in {yes, no}`. Exclude `void`, non-finalized, and `result = scalar`.
- Route by `settlement_ts` against `GET /historical/cutoff`: markets settled before the cutoff are pulled from `/historical/*`, after from the live endpoints.
- The fillable universe (the PRIMARY calibration population) additionally requires a two-sided quote at the entry lead time and `volume_fp` strictly greater than zero. The all-finalized population is reported only as a descriptive contrast.
- Every filter records its dropped-row count in a committed survivorship audit artifact.

## 7. Calibration measurement parameters (frozen)

- Equal-count (quantile) bins primary, equal-width cross-check, at B in {10, 15, 20}.
- Minimum realized-YES count per bin: 30. A bin or stratum that cannot meet this is reported as underpowered and falls back to the binning-free diagnostics (Spiegelhalter z and the isotonic fit).
- Wilson score confidence intervals at 95 percent, clustered at the event level. Clopper-Pearson reported alongside for the most extreme longshot bins.
- Spiegelhalter z-test primary (on the event-clustering-reduced effective N); Murphy decomposition and Brier reported; per-bin binomial with Holm correction across bins; Hosmer-Lemeshow at G in {10, 20} subordinate.

## 8. Cost model parameters (frozen, fee schedule CONFIRMED)

- Per-fill fee `round_up_to_cent(k * C_fill * P * (1 - P))`. The schedule is confirmed from the official Kalshi fee PDF, effective Feb 5, 2026 (transcribed in [`reference/fee-schedule-2026-02-05.md`](reference/fee-schedule-2026-02-05.md), encoded in `src/kalshi_flb/fee_schedule.py`). Coefficients:
  - Taker: k = 0.07 general; k = 0.035 for index series (ticker prefix `KXINX`/`KXNASDAQ100`); k = 0 for the listed no-fee series.
  - Maker: the maker fee is the EXCEPTION, not the rule. k = 0 (FREE) on standard/unlisted markets; k = 0.0175 only on the ~70 listed maker-fee series; k = 0.00875 on KXINXY/KXNASDAQ100Y; k = 0 elsewhere.
- This is load-bearing for the kill gate: the exploitable favorite-end edge is captured as a maker, and the maker side is fee-free on the long tail (most markets) and fee-bearing only on the marquee series. The gate must price each series with its actual rule, not an average. The roster changes; a schedule change amends this section and the reference doc with the new effective date and re-evaluates the gate.
- Spread: empirical, from the candlestick `yes_bid`/`yes_ask` at the entry time. Not a constant.
- (1-p) capital accounting: returns are per dollar of capital committed.
- Capacity cap per contract: min(depth cap = 0.25 of displayed size at the entry price, volume cap = 0.10 of average daily volume, position limit from the per-series rulebook).
- Maker non-fill: a resting maker order fills only on trade-through; the fill probability is estimated from data (not frozen, fit out-of-sample).

## 9. Kill-gate thresholds (frozen)

Evaluated at the Phase 2 checkpoint on the gate window, within category and tradeable horizon, on the fillable universe. Kill if ANY holds:
1. The net-of-cost favorite-end edge has a one-sided 95 percent lower confidence bound (event-clustered Wilson or stationary-bootstrap) at or below zero.
2. The per-bucket mispricing has a calendar-time trend whose OLS slope is negative and significant at the 5 percent level over the gate window, and whose linear projection puts the net edge at or below zero within a two-year horizon from 2026-05-31.
3. The capacity ceiling (the largest size meeting the section 8 caps at which the net edge remains positive) is below the minimum-viable per-market size, frozen at 200 contracts.

## 10. Final-bar thresholds (frozen)

If the study proceeds past the gate, the headline edge is credited only if, at the pre-registered minimum-viable size of 200 contracts:
- the Deflated Sharpe Ratio exceeds 0.95 (the engine's existing bar), with N the fully-counted family size, AND
- the Hansen SPA p-value for the best variant is below 0.05 over the validation window, AND
- the calibration miscalibration that motivates the trade is independently significant by the Spiegelhalter z-test on the gate window.

The capacity curve is reported as descriptive; the binding claim is at 200 contracts, not at a reverse-engineered ceiling.

## Amendment log

- 2026-06-15: initial freeze (this document).
- 2026-06-15: scope confirmed GENERAL by the project owner: all categories (section 1) and both sides of the variant family (section 5, buy-favorite and fade-longshot). No narrowing to a single category or a single side.
- 2026-06-15: fee schedule CONFIRMED from the official PDF (effective Feb 5, 2026); section 8 updated from provisional to confirmed. Key correction: the maker fee is free on standard markets and charged only on the listed series (previously assumed a flat general maker fee).
- 2026-06-16: entry lead-time grid FROZEN (section 3), resolving the METHODOLOGY section 12 open item before any gate is scored. One representative lead per horizon band (30m / 6h / 3d / 14d / 45d), with H3 (3 days) as the primary first-pass lead. Frozen from the band definitions, not fit to any measured outcome. Also frozen for the gate first pass: the maker fill is modeled at the candle mid (the calibration price), the taker at the ask; the per-market fee is charged once at entry; capital committed is the fill price (the (1-p) base); the capacity ceiling is the volume-participation proxy (0.10 of average daily volume), with order-book depth, the per-series position limit, and square-root market impact deferred to Phase 3 and the criterion-3 verdict stated asymmetrically (a proxy-driven kill is robust, a proxy-driven pass is provisional).
- 2026-06-16: gate aggregation rules FROZEN (the previously underspecified resolution of section 9, fixed before any gate is scored). (a) Criterion 3 fires when the MEDIAN volume-participation ceiling of the favorite-band markets in the cell is below the 200-contract minimum-viable size; the per-market net-edge-conditioned ceiling (the largest size at which the net edge stays positive) is deferred to Phase 3, so the criterion uses the unconditional volume proxy as a conservative upper bound. (b) The overall gate verdict is KILL if the pre-registered primary (the pooled H3 cell at threshold 0.85) fires any criterion, OR if a MATERIAL FRACTION of the powered per-category H3 cells fire a criterion, defined as at least three powered category cells with strictly more than half killing; PROCEED if the primary survives and the strata do not materially kill; INCONCLUSIVE if the primary is underpowered. The favorite band is "at or above" the threshold (inclusive), and a per-category-or-horizon cell with fewer than 30 favorite-band observations or fewer than two event clusters (three for the calendar-trend criterion) is reported as underpowered and never an auto-kill.
