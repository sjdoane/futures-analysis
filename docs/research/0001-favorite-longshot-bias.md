# 0001: The favorite-longshot bias on Kalshi, a research synthesis

Status: Phase 0 research, complete and awaiting design review.

## 1. Purpose

This note synthesizes the literature that bears on one question: is the favorite-longshot bias (FLB) in Kalshi prediction markets exploitable after realistic transaction costs and capacity limits? It draws four source notes together into a single evidence base and a set of testable predictions. It is the empirical and theoretical foundation; the translation into measurement and validation design lives in [`../../METHODOLOGY.md`](../../METHODOLOGY.md).

The four source notes:
- [`sources/flb-empirical-survey.md`](sources/flb-empirical-survey.md): the empirical record, from horse racing through prediction markets, including the decisive Kalshi-specific paper.
- [`sources/flb-theory-and-decay.md`](sources/flb-theory-and-decay.md): the four theory families and the conditions under which the bias should decay.
- [`sources/kalshi-microstructure-api-fees.md`](sources/kalshi-microstructure-api-fees.md): the Kalshi data model, the fee schedule, microstructure, the API, and the survivorship hazards.
- [`sources/calibration-and-validation-stats.md`](sources/calibration-and-validation-stats.md): calibration measurement, walk-forward design, the deflated Sharpe ratio, White's reality check, and capacity analysis.

The audience is a quant researcher or recruiter who wants to confirm that the design rests on the actual literature, that the headline magnitudes were sourced rather than assumed, and that the study knows where its own uncertainty lives.

## 2. The canon at a glance

| Question | Primary evidence | Headline result | What it implies for this study |
|---|---|---|---|
| Is there an FLB on Kalshi? | Burgi, Deng, Whelan 2026 (CEPR DP20631) | Clear classic FLB: 5c contracts win about 4.18 percent, 95c win about 95.83 percent; sub-10c lose over 60 percent; 50c-plus earn a small positive return. | The bias is real and well-identified. The question is exploitability, not existence. |
| Where is the exploitable edge? | Burgi-Deng-Whelan; Berg-Rietz IEM | On the FAVORITE end, captured as a maker (limit orders), not the longshot end and not as a taker (takers about -32 percent vs makers about -10 percent on average). | The simplest exploiting strategy is a maker buy of favorites, not a longshot fade. |
| How big is the edge? | Burgi-Deng-Whelan | Single-digit percent per trade gross on 50c-plus contracts, with high per-trade variance, measured when makers paid no fee. | Small and fragile. Must be recomputed net of the current maker fee. |
| Does it persist? | Le 2026 (292M trades); Page-Clemen; McLean-Pontiff | The bias is a long-horizon, category-specific calibration surface (slope 0.99 at the final hour rising to 1.32 beyond a month), strongest in politics, near-perfect at close. Published anomalies decay. | Measure within category and horizon; expect decay; test for it. |
| Is it a free lunch or a premium? | Shin 1991-1993; Green-Lee-Rothschild | Supply-side models say the longshot premium compensates the price-setter for adverse selection. | A fade may collect an adverse-selection premium that reverses around informed flow. Address head-on. |
| What kills it after costs? | Kalshi fee schedule; capacity | Per-fill 1-cent fee round-up, bid-ask spread on thin books, position limits, low per-market volume. | Capacity, not signal, is the binding constraint. |

## 3. The empirical picture

The FLB is one of the oldest documented departures from market efficiency, established in pari-mutuel horse racing (Griffith 1949, Snyder 1978, Thaler-Ziemba 1988): favorites are close to fairly priced while longshots carry a steep negative expected return (roughly -5.5 percent on favorites versus -61 percent at 100/1 in US racing). It is not universal: baseball and hockey money lines show a reverse bias, and betting exchanges with near-zero margins (Betfair) show a markedly smaller bias than margin-taking bookmakers. The cleanest read-across to Kalshi is the exchange evidence: a low-margin, order-book venue should show a smaller bias than a traditional book, concentrated at the longshot end.

For prediction markets specifically the evidence is genuinely mixed, and this is the single most important honest caveat in the synthesis. The Iowa Electronic Markets show NO classic FLB (Berg-Rietz) and instead an intermediate-horizon overconfidence that vanishes by close; Intrade shows a classic FLB but only at long horizons (Page-Clemen); Kalshi shows a strong classic FLB (Burgi-Deng-Whelan). These reconcile only if the bias is structured by horizon and venue, which is exactly what the largest modern study finds: Le (2026), across 292 million trades on Kalshi and Polymarket, shows calibration is a multidimensional surface, near-perfect within an hour of resolution and compressed toward 50 percent at long horizons, strongest in politics and opposite-signed in weather at short horizons. A single "the FLB on Kalshi is X percent" number would be measuring an average that exists in no individual market.

The decisive anchor is Burgi, Deng, and Whelan (2026), the first systematic transaction-level study of Kalshi pricing. It establishes the classic FLB on Kalshi directly, localizes the exploitable edge to the favorite end and to makers (limit-order providers), and reports that even there the gross edge is single-digit percent per trade with high variance. Critically, that maker edge was measured in a period when makers paid no fee; Kalshi introduced maker fees in 2025, which attacks precisely the corner where the edge lived. Our study independently re-measures the bias and prices the favorite-end edge net of the current fee schedule, realistic fills, and capacity.

## 4. Why the bias exists, and when it should decay

Four non-exclusive theory families explain the FLB (full treatment in the theory note): preference-based (risk-love), belief-based (prospect-theory overweighting of small probabilities, the channel Snowberg-Wolfers 2010 find dominant and that the Kalshi authors invoke), market-structure (Shin-style adverse-selection premia and supply-side "manufactured bias" models), and limits-to-arbitrage (why rational capital does not erase it, sharpened by the (1-p) capital cost of fading a longshot, which is highest exactly where the bias is largest).

The interpretive tension that matters most: if the bias is belief-side misperception plus arbitrage frictions, a maker capturing the favorite-end edge earns a genuine, decaying premium. If part of it is a Shin adverse-selection premium, the same trade is compensated risk, not a free lunch, and bleeds when an informed counterparty is present. Our design must distinguish these by testing whether returns deteriorate around informed flow (near resolution, in information-rich categories).

Decay is governed by a fifth literature. McLean-Pontiff (2016) document large post-publication anomaly decay; the Whelan paper itself publicizes this edge. Venue maturation, rising liquidity, and professional entry shrink the bias (the Betfair and Ottaviani-Sorensen evidence). The synthesis prior is therefore "real now, expected to decay," largest early, in thin and retail-dominated categories, at long horizons, and at the price extremes. Seven concrete decay signals in our own data are enumerated in the theory note and carried into the methodology.

## 5. What the literature tells us to expect

- A classic FLB is present on Kalshi and statistically robust. Existence is not in doubt.
- The exploitable side is the favorite end as a maker. The longshot end is large in return terms but is the side you cannot profitably take, and fading it costs (1-p) of capital exactly where the bias is largest.
- The gross edge is small (single-digit percent per trade) and was measured before maker fees existed.
- The bias is a surface over price, horizon, category, and trade size, near-perfect at close. Pooling overstates what is tradable.
- Capacity is the binding constraint: low per-market volume, high per-trade variance, position limits.
- The honest prior is a small, capacity-bound, possibly decaying or premium-not-edge result. A well-reasoned null is the expected outcome and an acceptable one.

This prior is why the study is structured around a kill gate after the calibration phase (see [`../../ROADMAP.md`](../../ROADMAP.md)): if the measured bias net of the cost floor is already inside the noise, we stop before building the full exploitation and validation harness.

## 6. Verification status

The Kalshi-specific magnitudes and the fee coefficients were corroborated across multiple independent sources but the primary PDFs (the Whelan paper, the Kalshi fee schedule) could not be parsed in full text during research. Per project rule 6, every load-bearing number is flagged in the source notes as pending in-data or in-document confirmation:
- The Whelan headline win rates and the maker/taker average returns are directionally confirmed across the CEPR, GWU, SSRN, and author listings; the finer figures (the +2.6 percent maker edge, the 33 percent per-trade std dev, the -20 percent whole-sample average) are marked pending full-text confirmation.
- The fee formula (0.07 taker, 0.0175 maker, 0.035 for INX/NASDAQ100, per-fill round-up) is corroborated across multiple 2026-dated guides and is consistent with Kalshi's official language, but the official PDF is behind an anti-bot wall. Visually confirming it is an explicit Phase 1 prerequisite before it drives the kill gate.

## 7. Reading order

1. This synthesis, for the lay of the land.
2. [`sources/flb-empirical-survey.md`](sources/flb-empirical-survey.md) and [`sources/kalshi-microstructure-api-fees.md`](sources/kalshi-microstructure-api-fees.md), the two most load-bearing notes for the study.
3. [`sources/flb-theory-and-decay.md`](sources/flb-theory-and-decay.md) for the structural "why" and the decay tests.
4. [`sources/calibration-and-validation-stats.md`](sources/calibration-and-validation-stats.md) for the statistical machinery.
5. [`../../METHODOLOGY.md`](../../METHODOLOGY.md) for how all of this becomes a measurement and validation design.
