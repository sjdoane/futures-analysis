# Favorite-Longshot Bias: Empirical Literature Survey

> Source note for the Kalshi FLB methodology. Research date: 2026-06-15.
> Scope: empirical evidence on whether the FLB is large enough, and exploitable enough, to trade after realistic transaction costs and capacity limits on Kalshi. Every numeric claim is tagged with the source it was verified from. Where a number could not be verified from primary text, it is flagged.

A note on conventions. "FLB" (classic direction) means longshots are overbet (overpriced relative to their realized win rate) and favorites are underbet. On a 1-99 cent binary contract this implies: contracts priced low resolve YES less often than their price implies; contracts priced high resolve YES more often. "Reverse FLB" is the opposite. The "calibration slope" framing used in some recent work measures whether prices are compressed toward 50 percent (slope greater than 1, classic FLB direction) or too extreme (slope less than 1, overconfidence).

---

## 1. Origins: pari-mutuel and horse racing

| Source | Venue / year | Headline result | Takeaway |
|---|---|---|---|
| Griffith, R.M. | American Journal of Psychology 62 (1949), pp. 290-294 | First documentation that subjective (market) probabilities overstate longshots' chances and understate favorites'. Specific magnitudes not verified from primary text here. | Origin point of the FLB literature. |
| Snyder, W.W. | Journal of Finance 33(4) (1978), pp. 1109-1118 | Odds-bracketed return study; net returns rise monotonically from deeply negative at long odds to near-zero/positive at short odds. The exact per-bracket table could not be extracted here (flagged); the qualitative pattern is corroborated across the survey sources below. | Established the FLB as a stable, replicable return gradient across odds buckets. |
| Thaler, R. & Ziemba, W. | Journal of Economic Perspectives 2(2) (1988), pp. 161-174 | Synthesizes the return-by-odds pattern: extreme favorites have near-zero or slightly positive expected return; extreme longshots lose roughly 30 to 60 cents on the dollar. | The widely cited "favorites are nearly fair, longshots are a tax" framing. |
| Jullien, B. & Salanie, B. | Journal of Political Economy 108(3) (2000), pp. 503-530 | 34,443 British horse races. Cumulative prospect theory fits better than expected utility; a pattern of local risk attitudes resembling Friedman-Savage. | FLB is consistent with probability misperception / non-EU preferences, not just risk-love. |
| Sauer, R. | Journal of Economic Literature 36(4) (1998), pp. 2021-2064 | Survey: wagering prices are, to first approximation, efficient forecasts; FLB is a documented departure explained by diverse information, heterogeneous agents, and transaction costs. | The standard JEL survey: prices are good forecasts but the FLB is a real, structured deviation. |
| Ottaviani, M. & Sorensen, P.N. | Handbook of Sports and Lottery Markets (c. 2008) | Taxonomy of five explanation classes: risk-love, misperception, market power by an informed bettor, informed-trader/late-betting models, uninformed-bookmaker response to insiders. FLB is "often to a greater extent" present in bookmaker markets than pari-mutuel. | The canonical map of competing explanations; FLB tends to be larger where a margin-taking bookmaker sets odds. |

Canonical magnitude to anchor on (from Snowberg-Wolfers Figure 1, see section 3): in US pari-mutuel racing, betting every favorite loses about 5.5 percent, random betting loses about 23 percent, and betting horses at 100/1 or longer loses about 61 percent.

---

## 2. Fixed-odds sports betting, exchanges, and reverse-FLB cases

| Source | Venue / year | Headline result | Takeaway |
|---|---|---|---|
| Woodland & Woodland | Journal of Finance 49(1) (1994), baseball | REVERSE FLB in MLB money-line betting: favorites overbet, underdogs underbet. | The FLB is not universal; in low-scoring two-outcome sports it can flip. |
| Woodland & Woodland and follow-ups | NHL: Journal of Sports Economics 12(1) (2011); MLB updates 2002-2003 | Reverse FLB found in NHL strong enough for profitable wagering; on re-examination the MLB reverse bias weakened to insignificance while the NHL bias persisted but attenuated. | Reverse-FLB findings are fragile and sample-dependent. |
| College sports | Quarterly Review of Economics and Finance 63 (2017) | Classic FLB persists in college basketball and football money-line markets. | Direction is sport-specific even within US sports. |
| Cain, Law & Peel | Bulletin of Economic Research 55(3) (2003) | Cross-market evidence linking FLB magnitude to bookmaker margin and insider presence. | FLB co-moves with the margin embedded in prices. |
| Betfair exchange (industry sources) | n/a | Exchanges book to roughly 100.5 to 101 percent (overround near zero) versus bookmakers at 105 percent-plus; longshot prices on the exchange are often several times better than the bookmaker show, while favorites are similar. | Low-margin venues show a markedly smaller FLB, concentrated at the longshot end. The most important read-across to Kalshi (a low-margin, exchange-style venue). |

Disagreement to flag: the sports literature does not speak with one voice. Racing shows robust classic FLB; baseball/hockey show reverse FLB that is itself unstable across re-estimations; college sports show classic FLB. Direction is an empirical question per market, not a law.

---

## 3. Prediction markets specifically

This is the load-bearing section for Kalshi, and where evidence is genuinely mixed.

| Source | Venue / year | Sample | Headline result | Takeaway |
|---|---|---|---|---|
| Wolfers & Zitzewitz | JEP 18(2) (2004) | Survey | Market forecasts are typically accurate and beat moderately sophisticated benchmarks. Does not establish a large FLB. | Baseline: prediction-market prices are good probability forecasts. |
| Berg & Rietz (Oliven-Rietz lineage) | International Journal of Forecasting (2018) | IEM binary markets | NO longshot bias detected on IEM. Instead an OVERCONFIDENCE bias at intermediate horizons (prices too extreme) that disappears at short horizons. Non-market (price-taking) orders carry the irrationality; limit-order (maker) traders drive prices to efficient levels. | A real prediction market with NO classic FLB. The maker/taker rationality split foreshadows the Kalshi result. |
| Page & Clemen | The Economic Journal 123(568) (2013), pp. 491-513 | Intrade transaction prices | Markets reasonably calibrated at short horizons; biased for distant events in the FLB direction. The FLB is concentrated in contracts traded well over 10 days before close. | FLB on prediction markets is a long-horizon phenomenon that decays as resolution approaches. Time-to-resolution is a first-order confound. |
| Leigh & Wolfers | Economic Record 82(258) (2006) | 2004 Australian election | Betting markets forecast better than polls and economic models. Calibration/FLB not the focus. | Political betting markets are strong forecasters; supports the "prices are informative" prior. |
| Berg, Nelson & Rietz | International Journal of Forecasting (2008) | IEM, 5 US presidential elections, 964 polls | Vote-share market prices beat polls 74 percent of the time; election-eve absolute error averaged about 1.33 percentage points. | Establishes prediction-market accuracy quantitatively; relevant for how much room exists for a tradable gap. |
| Burgi, Deng & Whelan | CEPR DP20631 / GWU FORC 2026-001 / SSRN 5502658, 2025-2026 | 46,282 distinct Kalshi contracts, 2021 to April 2025, transaction-level | CLEAR classic FLB on Kalshi. Contracts under 10c lose over 60 percent; contracts above 50c earn small positive returns. Takers average about -32 percent vs makers about -10 percent; both show FLB, more pronounced for takers. (As reported, pending full-text confirmation: makers buying 50c-and-over earn about +2.6 percent per trade with a per-trade std dev around 33 percent; whole-sample average return about -20 percent.) | The decisive Kalshi-specific study. Classic FLB is present and the exploitable edge sits on the FAVORITE end, captured by makers (limit orders), not takers. |
| Le, N.A. | arXiv 2602.19520, 2026 | 292 million trades, about 327,000 binary contracts, Kalshi + Polymarket | Calibration is multidimensional. Universal horizon effect: mean calibration slope rises from 0.99 within one hour of resolution to 1.32 beyond one month (compressed toward 50 percent far out = classic FLB direction; near-perfect at close). Politics persistently underconfident; weather overconfident at short horizons; sports well-calibrated short-to-medium then underconfident beyond a month. Large political trades amplify underconfidence on Kalshi (delta about 0.53), not on Polymarket. | The bias is not one number; it is a surface over (price, horizon, category, trade size), near-perfect at close. |

Where the prediction-market evidence disagrees, explicitly:
- IEM (Berg-Rietz) finds NO classic FLB and instead intermediate-horizon overconfidence. Kalshi (Burgi-Deng-Whelan) finds a strong classic FLB. Intrade (Page-Clemen) finds classic FLB but only at long horizons. These are reconcilable if the bias is horizon- and venue-structured (Le 2026's thesis), but they are NOT a unanimous "prediction markets show FLB" result.
- Outside the Kalshi paper and Le 2026, Kalshi-specific calibration evidence is thin. Most historical prediction-market FLB literature is IEM and Intrade, both of which differ from Kalshi (IEM had no fees and tiny scope; Intrade had different microstructure). Treat any racing or IEM/Intrade magnitude as a prior, not a Kalshi estimate.

---

## 4. The empirical shape: where is mispricing largest?

Across venues the gap is overwhelmingly concentrated at the LONGSHOT (low-price) end, and is largest in proportional (return) terms even when small in absolute (probability) terms.

Verified Kalshi shape (Burgi-Deng-Whelan, the only direct Kalshi quantification found):
- Contracts at 5c win about 4.18 percent of the time (mispricing about -16 percent in return terms); contracts at 95c win about 95.83 percent.
- Under 10c: average loss over 60 percent of money.
- Returns improve monotonically as price rises through the 10c-50c band.
- Above 50c: small positive returns; above 70c, statistically significant small positive post-fee returns.
- Price distribution is heavily bimodal, with most contract-observations priced under 10c or over 90c and few in the middle. This matters for capacity (section 5).

Verified horse-racing shape (Snowberg-Wolfers, US starts 1992-2001): return is roughly flat near -18 percent across the 4/1 to 9/1 range, about -5.5 percent at the favorite extreme, about -23 percent for random, and about -61 percent at 100/1-plus. The slope steepens sharply only at the extreme longshot end.

Verified horizon shape (Le 2026): calibration slope 0.99 within one hour of resolution rising to 1.32 beyond a month.

Functional summary for the 1-99c range on Kalshi: the price-to-realized-win gap is small and slightly favorable above about 50 to 70c (a few points of edge, capturable mostly as a maker), roughly fair in the middle, and steeply unfavorable below about 20c and especially below 10c. The exploitable side is the favorite end, and the magnitude there is single-digit percent per trade gross.

---

## 5. Confounds in measuring FLB

1. Small realized counts in extreme bins. Longshot bins (especially under 5c) resolve YES rarely, so realized win rates are estimated from few successes and are noisy; the eye-catching "-60 percent under 10c" carries wide confidence intervals. Do not over-fit the deepest longshot bins.

2. Favorite-end vs longshot-end asymmetry. The longshot end shows huge negative returns but is hard to short profitably (you would be selling the cheap side, i.e. buying the expensive complement); the favorite end shows small positive returns that are the actually-tradable edge. The headline "-60 percent" is not the edge you can earn.

3. Fee drag. Kalshi's per-contract fee is maximized at P = 0.5 and small at the extremes (see microstructure note). The favorite-end edge for makers was measured in a period when makers paid no fee; after maker fees were introduced (about May 2025), that corner is directly attacked. Any current estimate must re-derive the favorite-end net edge under the current maker fee, not the pre-2025 numbers.

4. Time-to-resolution. FLB on prediction markets is largely a long-horizon effect (Page-Clemen; Le; Berg-Rietz). A measurement that pools all horizons overstates the bias relative to what is tradable near resolution.

5. Category mix. The bias is domain-specific (Le 2026). Pooling categories produces an average that exists in no single market. Measure within category.

6. Sample selection / double-counting. The Kalshi paper includes the same contract at multiple points in its life and clusters standard errors at event and contract level. The Yes/No symmetry means naively pooling both sides doubles the apparent sample without new information. Any independent measurement must cluster and must not treat the two sides of one binary as independent observations.

7. Microstructure / maker-taker confound. The same contract has very different realized returns depending on whether you took or made the price (takers about -32 percent vs makers about -10 percent). A backtest using last-trade or mid prices will not reflect the returns available to a maker who must post and risk non-execution, nor the worse fills a taker actually gets.

---

## 6. Design implications

Measurement design
- Bucket by price (1-99c, e.g. 10c bands or finer near the extremes), and within each band compute realized YES rate and realized return with event-and-contract-clustered standard errors. Replicate the paper's Mincer-Zarnowitz-style regression (resolved outcome minus price on price) per category and per time-to-resolution band, restricting to Yes contracts only.
- Stratify by (a) time-to-resolution, (b) category, and (c) maker vs taker fill assumption. Do not pool.
- Use the current fee schedule (maker fees now exist). The pre-2025 maker free-ride is the source of the only documented positive edge; that edge must be recomputed net of the current maker fee.
- Treat deep-longshot bins as noisy; report CIs and do not headline point estimates from bins with few realized YES.

Where the edge is, and how big
- The exploitable corner is the FAVORITE end (contracts about 50c and above), captured as a maker (limit orders), not the longshot end and not as a taker. The directly measured gross edge there is small (single-digit percent per trade) and was measured pre-maker-fee, with high per-trade variance.
- After realistic costs the picture is worse: the current maker fee did not exist when that edge was measured; the edge assumes maker fills, but some maker orders go unmatched and posting size moves you to worse prices; and the high per-trade variance means the strategy needs many independent bets to realize the mean.
- Capacity is the binding constraint, not signal. The reasons the bias has not been arbitraged away are small per-market volumes, high return variance, and (until recently) limited awareness, which will erode now that the bias is published. This matches the section 2 read-across: low-margin venues show a SMALL FLB.

Honest bottom line for the kill/continue decision
- A classic FLB is real and well-identified on Kalshi, concentrated on the favorite end, capturable only as a low-fee maker, at single-digit-percent gross per trade, with high per-trade variance and tight capacity per market. The longshot end shows large negative returns but is not the side you can profitably take.
- After the current maker fee, partial fills, adverse selection on resting orders, and capacity limits, the net edge is materially smaller and may not clear a sensible hurdle. The IEM null result (no FLB; price-takers irrational, price-makers efficient) is a direct cautionary precedent.
- Suggested kill criterion: if a within-category, within-horizon, maker-fill, current-fee backtest does not show a net positive expected return on 50c-plus contracts whose lower confidence bound exceeds (transaction costs plus a risk charge for the high per-trade variance) at a capacity above a minimum viable per-market size, kill it. The honest prior from this literature is that the surviving net edge is small and capacity-bound.

---

## Verified source URLs

- Snowberg & Wolfers 2010 (NBER w15923): https://www.nber.org/system/files/working_papers/w15923/w15923.pdf
- Thaler & Ziemba 1988 (JEP): https://pubs.aeaweb.org/doi/pdf/10.1257/jep.2.2.161
- Jullien & Salanie 2000 (JPE): https://www.journals.uchicago.edu/doi/abs/10.1086/262127
- Sauer 1998 (JEL): https://ideas.repec.org/a/aea/jeclit/v36y1998i4p2021-2064.html
- Ottaviani & Sorensen FLB survey: https://web.econ.ku.dk/sorensen/papers/FLBsurvey.pdf
- Snyder 1978 (Journal of Finance): https://onlinelibrary.wiley.com/doi/abs/10.1111/j.1540-6261.1978.tb02051.x
- Woodland & Woodland 1994 baseball: https://onlinelibrary.wiley.com/doi/10.1111/j.1540-6261.1994.tb04429.x
- Woodland & Woodland NHL 2011: https://ideas.repec.org/a/sae/jospec/v12y2011i1p106-117.html
- College basketball/football FLB 2017 (QREF): https://www.sciencedirect.com/science/article/abs/pii/S1062976916000041
- Betfair exchange margin/longshot pricing: https://www.timeform.com/betting/betfair-exchange-education/favourites-and-longshots
- Wolfers & Zitzewitz 2004 (JEP, NBER w10504): https://www.nber.org/papers/w10504
- Berg & Rietz, IEM longshots/overconfidence: https://www.biz.uiowa.edu/faculty/trietz/papers/longshots.pdf
- Page & Clemen 2013 (Economic Journal): https://onlinelibrary.wiley.com/doi/abs/10.1111/j.1468-0297.2012.02561.x
- Leigh & Wolfers 2006 (NBER w12053): https://www.nber.org/papers/w12053
- Burgi, Deng & Whelan, "Makers and Takers": https://www.karlwhelan.com/Papers/Kalshi.pdf ; https://www2.gwu.edu/~forcpgm/2026-001.pdf ; https://cepr.org/publications/dp20631 ; SSRN 5502658
- Le 2026, "Decomposing Crowd Wisdom" (arXiv 2602.19520): https://arxiv.org/abs/2602.19520
- Green, Lee & Rothschild, "The Favorite-Longshot Midas": https://jacobslevycenter.wharton.upenn.edu/wp-content/uploads/2018/08/The-Favorite-Longshot-Midas.pdf

> Verification note (project rule 6): the Kalshi paper PDFs could not be parsed in full text during research; the directionally confirmed magnitudes (sub-10c lose over 60 percent, 5c wins about 4.18 percent, 95c wins about 95.83 percent, takers about -32 percent vs makers about -10 percent) were corroborated across the CEPR, GWU, SSRN, and author listings. The finer figures marked "as reported, pending full-text confirmation" (+2.6 percent maker edge on 50c-plus, -20 percent whole-sample average, 33 percent per-trade std dev) must be confirmed against the paper's full text and re-derived against our own pull before being stated as fact.
