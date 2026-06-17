# Is the favorite-longshot bias on Kalshi exploitable net of costs and capacity?

A research study. The headline finding: the favorite-longshot bias on Kalshi is
real and net-positive when captured as a maker on the favorite end, but it is
capacity-bound below an investable size. The pre-registered uniform strategy is
killed at the calibration gate by capacity, not by the edge being inside the
noise. Capacity is the single dimension that differs most between the thin
2023-2024 gate window and the deeper current market, so the kill is partly
regime-specific: a small, capacity-managed strategy on the deepest favorites is a
narrow but genuine corner that the broad strategy is not.

This report presents the calibration measurement and the kill-gate decision
(study Phase 2). The out-of-sample validation of the surviving corner (Phase 4)
is not performed here and is noted as the open question.

---

## 1. The question and the stance

One question: is the favorite-longshot bias (FLB) in Kalshi prediction markets
exploitable after realistic transaction costs and capacity limits? The existence
of the bias is not in question. The literature (Burgi, Deng and Whelan 2026; Le
2026) establishes that classic FLB is present on Kalshi, that the exploitable
corner sits on the favorite end captured as a maker, and that it is single-digit
percent per trade before the maker fee existed. What is open is whether the edge
survives the current fee schedule, realistic fills, the (1-p) capital cost, a
multiple-testing correction, and capacity.

The stance is deliberately adversarial toward our own result. A well-reasoned
null is a success; an overfit high-Sharpe backtest is a failure. The analysis
plan, the strategy variant family, the price-band thresholds, the strata, the
cost arithmetic, the capacity proxy, and the kill-gate thresholds were all frozen
in a dated pre-registration before any result was computed, so the multiple-
testing count is honest and nothing was tuned to the outcome.

## 2. Data

The sample is every Kalshi binary market with a settlement timestamp in
2023-01-01 to 2026-05-31, pulled series by series from the public market-data
API (read-only, no purchase). The gate window is 2023-01-01 to 2024-12-31; the
2025-01-01 to 2026-05-31 span is reserved for out-of-sample validation and is
structurally fenced off everywhere a number feeds the gate.

The gate window holds 37,225 finalized YES/NO markets, of which 26,643 traded
(positive volume) and 25,917 carry a candlestick history. Entry prices come only
from the candlestick `price_as_of` accessor at a fixed lead before close (the
primary lead is three days), never from the post-close terminal price fields. The
series-to-category map was recovered by a one-call join (99.98 percent matched).

One fact about the gate window is load-bearing for interpretation: it is the
early-Kalshi regime. About 58 percent of the traded markets are Weather, with
Economics, Entertainment, Politics and the Commodities/Companies bucket each a
few thousand, almost no Sports (four markets), and Crypto and Financials excluded
at the pull. The category composition, not only the calendar, differs from the
current market.

## 3. Methodology, in brief

The full methodology and its five validity disciplines are in
[`METHODOLOGY.md`](METHODOLOGY.md) and the frozen plan in
[`PRE_REGISTRATION.md`](PRE_REGISTRATION.md). The load-bearing pieces:

- No lookahead. The entry price is the prevailing two-sided mid read via
  `price_as_of(t)` at `t = close - lead`, with first-touch entry disallowed; the
  outcome label is gated on the settlement timestamp. The same candle supplies
  both the calibration price and the trading spread.
- No leakage. The calibration that localizes the FLB is computed only on the gate
  window; the variant family was pre-registered from literature priors before any
  reliability diagram was seen.
- Survivorship and the fillable universe. The primary population is the fillable
  universe (traded with a two-sided quote at entry), not all finalized markets,
  so the headline is not measured on a different population than the one a
  strategy could trade.
- Event clustering. Mutually-exclusive sibling markets are not independent draws,
  so every interval and test clusters on the event ticker (a cluster-robust
  proportion variance, a cluster-robust mean standard error, a cluster bootstrap,
  and an event-cluster Spiegelhalter test).
- Honest costs. The net-of-cost return per dollar of capital nets the per-fill
  fee (the confirmed Feb 2026 schedule, on which the maker side is free on the
  long tail and charged only on the listed marquee series), the empirical
  half-spread, and the (1-p) capital base.

Each statistical helper is tested against a hand-computed or literature value,
and the implementation passed a multi-agent adversarial review (the lookahead
barriers and the cost arithmetic were independently confirmed correct).

## 4. Calibration and the favorite-longshot bias

The favorite-longshot bias is unmistakable in the gate window. Figure 1 plots the
realized YES frequency against the entry price, with event-clustered Wilson
intervals. High-price favorites sit above the perfect-calibration diagonal
(they win more often than their price implies) and the mid-range sits below it.

![Calibration and the FLB](docs/figures/fig1_calibration.png)

The event-cluster Spiegelhalter test rejects calibration decisively. The gross
calibration gap (realized minus price) by price decile makes the shape explicit:
roughly -14 to -16 points in the 0.40 to 0.60 deciles, then +4 to +7 points in
the 0.60 to 0.90 favorite deciles. The favorite end is underpriced, exactly the
corner the literature points to.

## 5. The net-of-cost edge

The bias survives costs on the favorite end. For the pre-registered primary cell
(buy-favorite, maker fill, threshold 0.85, three-day lead, pooled across
categories), the net-of-cost return is a mean of +2.78 percent per dollar of
capital with a one-sided 95 percent event-clustered lower bound of +2.19 percent;
the cluster-bootstrap cross-check agrees at +2.17 percent (1,601 favorite
observations in 710 events). The edge is positive in every powered category
(Figure 3): Politics +6.11 percent (lower bound +4.75), Economics +3.27 (+2.36),
the Commodities/Companies bucket and Other +2.63 (+1.48), Weather +2.37 (+1.71),
Entertainment +1.53 (lower bound about zero); Financials is underpowered at
fourteen observations.

![Net edge by category](docs/figures/fig3_category.png)

The edge is not decaying within the gate window: the calendar-time slope of the
net edge is slightly positive and not significant (p about 0.20). So on the two
signal-side criteria, the favorite-maker FLB is a real, positive, stable edge.

One economic caveat is visible in the prices. The median favorite entry price is
about 0.975, so this is an extreme-favorite trade: a strong return per dollar of
committed capital, but a small absolute dollar profit per contract because the
(1-p) capital base is high.

## 6. Capacity, and the kill

The binding constraint is capacity. The volume-participation ceiling (0.10 of
average daily volume, the only depth measure available from public data) is a
median of about 6 contracts on the favorite band, and 94.9 percent of the
favorite markets fall below the pre-registered 200-contract minimum-viable size.
Capacity binds at every category (median ceilings from 1.7 for Other to 18.1 for
Entertainment) and at every horizon (even the most liquid near-close horizon has
a median ceiling of about 49). A proxy-driven kill is robust: the true ceiling is
the minimum of the volume cap, the order-book depth cap, and the per-series
position limit, so it is at most the volume proxy, and depth and the position
limit are deferred to a later phase only as further-tightening factors.

The three frozen kill-gate criteria therefore resolve as: criterion 1 (the edge
is inside the noise) does NOT fire (the lower bound is +2.19 percent, positive);
criterion 2 (a significant decline projecting below break-even) does NOT fire;
criterion 3 (the capacity ceiling is below the minimum-viable size) FIRES.

Verdict: KILL, on capacity. The favorite-longshot edge is real and net-positive
as a maker, but it is not realizable at the pre-registered size on the thin
2023-2024 markets. A kill at the gate is a complete, reportable result, reached
cheaply before any exploitation or validation machinery was built.

## 7. Can the capacity constraint be addressed?

Capacity is the dimension that differs most between the gate window and the
current market, so the kill may be regime-specific. We probed this strictly
outcome-blind: measuring market depth (the entry quote and the traded volume)
never consults a resolution or fits a strategy, so it does not consume the
reserved validation window's predictive information.

The overall 2025-2026 market is two to three times deeper than the gate window
(the median volume-participation ceiling rises from 26.7 to 60.8 contracts, the
fraction clearing 200 from 14.2 to 33.5 percent), and Sports has exploded from
four markets to over 769,000. On the favorite band the gate actually scored, a
20,000-market 2025 sample (382 favorites) gives a median ceiling of 15.2
contracts (up from 6.3) with 18.3 percent now clearing 200 and a ninetieth
percentile of about 505 (Figure 2). The 18.3 percent is an understatement because
Crypto and Financials, likely the deepest categories, were excluded at the pull.

![Capacity, gate versus 2025 favorites](docs/figures/fig2_capacity.png)

The decision: capacity can be MANAGED at small scale, but it cannot be
eliminated. You cannot make thin markets deep, so the median favorite still
absorbs only about 15 contracts even in 2025 and the broad uniform strategy stays
capacity-bound in both regimes (the kill holds). But the strategy never needed
large per-market positions: it can aggregate thin positions across the roughly 18
percent of favorites (plus the excluded deep categories) that individually clear
the minimum-viable size. A rough sizing puts the deployable aggregate in the
favorite corner on the order of one to two million dollars per year at the
measured per-dollar return. That is a viable SMALL strategy with marginal
per-market economics (the one-cent per-fill fee floor and the per-market
operational overhead are large relative to the dollar profit on a thin market),
and a hard ceiling against meaningful scale. For a small automated operator the
deep-favorite corner is plausibly exploitable; for scale it is not.

## 8. Why the bias exists, and when it should decay

The favorite end being underpriced is consistent with a retail belief-side
mispricing (longshots are overbought, favorites left cheap) more than a pure
adverse-selection premium: the calendar trend is flat-to-positive rather than
decaying, and the gap concentrates at the price extremes. The five computable
decay signals (calendar trend, liquidity, category, horizon, price-extreme
concentration) all point the same way within the gate window. The two signals
that would discriminate a belief-side decay from an informed-flow premium most
sharply, the trade-size and participant mix and the realized maker-fill rate,
require per-trade and private-fill data the study does not have and are deferred.
The structural prediction is that the bias should compress as the market deepens
and matures, which is exactly the direction the capacity probe shows for depth,
while the calibration gap itself remains to be re-measured out-of-sample.

## 9. Limitations, stated plainly

- The maker fill is modeled at the candle mid (an upper bound). The maker
  non-fill probability, the difference between a resting order and a guaranteed
  fill, is a Phase 3/4 quantity and is not applied here, so the +2.78 percent is
  optimistic on the fill side.
- The capacity proxy is volume-only. Order-book depth, the per-series position
  limit, and square-root market impact are deferred; they only tighten the
  ceiling, so the kill is conservative.
- The favorite-capacity sample is 382 markets, so the 15.2 median and the 18.3
  percent carry a sampling standard error of roughly two points; the direction is
  robust, the second decimal is not.
- The 2025-2026 EDGE is unmeasured. The capacity probe establishes depth, not
  that the FLB calibration gap holds out-of-sample. That is the reserved Phase 4
  question.
- The result is about Kalshi over the studied window. The category mix is
  non-stationary and the gate window is Weather-heavy; conclusions are
  conditioned on it.

## 10. Conclusion and recommendation

The favorite-longshot bias on Kalshi is real and net-positive when captured as a
maker on the favorite end, and it is capacity-bound below an investable size for
the broad strategy in both the gate window and the current market. This confirms
the honest prior almost exactly: capacity, not signal, is the binding constraint.

The pre-registered uniform strategy is correctly killed. The one path that is not
killed is a small, capacity-managed strategy confined to the deepest favorites
(and the excluded Crypto and Financials), whose viability is improving as the
market deepens but whose out-of-sample edge has not been established. Whether that
narrow corner justifies building and validating the full exploitation machinery
is a portfolio decision about a strategy that is, by construction, small.

## 11. Reproducibility

Every number here regenerates from committed code and artifacts on the study
venv. The kill-gate verdict is `results/gate/series-20260616T042821Z.json` (the
per-cell verdicts, the reliability summary, the decay signals, the audit chain,
and the snapshot, candle, and series-map fingerprints). The capacity-probe
findings are `results/capacity_probe_2025.md`. The figures regenerate via
`python scripts/figures.py`. The gate runs via `python scripts/run_gate.py`. The
test suite (every statistical helper against a hand-computed or literature value)
runs via `uv run pytest`.
