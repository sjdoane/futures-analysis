# Favorite-Longshot Bias: Theory and Decay Conditions

> Source note for the Kalshi FLB methodology. Research date: 2026-06-15.
> Study question: is the favorite-longshot bias (FLB) in prediction markets exploitable after realistic transaction costs and capacity limits, using Kalshi data?
> This note surveys the THEORETICAL explanations for why the FLB exists and the conditions under which it should decay. It is a literature map plus a design-implications section, not an empirical result. Numbers attributed to a paper are that paper's, not ours.

---

## Executive summary

- The FLB is the empirical regularity that, ordered by price, low-probability contracts (longshots) are overpriced and high-probability contracts (favorites) are underpriced. It is described in the recent prediction-market literature as one of the most robust findings in the field, and it has been documented directly on Kalshi.

- There are four theory families, and they are not mutually exclusive: (1) preference-based (risk-love / utility of gambling), (2) belief-based (probability misperception, prospect-theory weighting, overconfidence), (3) market-structure (insider / adverse-selection models where the price-setter widens longshot odds, and supply-side "the maker manufactures the bias" models), and (4) limits-to-arbitrage (why rational money does not fully correct it). Decay is governed by a fifth literature: post-publication anomaly decay, liquidity, sophistication, and the fee/margin regime.

- The literature genuinely disagrees on the dominant driver. Snowberg and Wolfers (2010) decompose risk-love versus misperceptions and conclude misperceptions (prospect-theory probability weighting) dominate. The Shin insider models and the Green-Lee-Rothschild "Midas" model instead locate the bias on the SUPPLY side (the price-setter), not in bettor preferences. On betting EXCHANGES (Betfair), the classic bias shrinks toward zero or even REVERSES, which is the strongest piece of evidence that market structure, not a fixed human preference, sets the magnitude.

- For Kalshi specifically the structural case is mixed-to-favorable for the bias being real and initially persistent: a regulated, retail-heavy, capital-limited, fee-bearing venue ticks the boxes that both the belief-based and the limits-to-arbitrage families predict produce and sustain a longshot premium. The same logic predicts the bias should DECAY over the platform's life as liquidity, professional participation, and arbitrageur entry rise, and as the strategy itself becomes known. The observable decay signals are a falling bias over calendar time, a bias concentrated in thin/illiquid and retail-dominated categories, and a bias that lives in the price extremes where the fee math and the (1-p) capital cost of fading a longshot bind hardest.

---

## 1. Preference-based explanations (risk-love / utility of gambling)

The oldest family. A representative bettor with accurate beliefs but a preference for risk (a locally convex utility-of-wealth segment, or a direct utility of gambling) will rationally accept the negative expected value of longshots because the small-probability-large-payoff structure delivers utility the expected-value calculation misses.

- **Weitzman (1965), "Utility Analysis and Group Behavior: An Empirical Study," Journal of Political Economy.** Headline claim: using final win-pool odds and realized returns, the representative racetrack bettor's implied utility function is risk-loving (convex), which rationalizes overbetting longshots. Takeaway: the FLB can be fit by a risk-loving representative agent without any belief error. URL: https://scholar.harvard.edu/files/weitzman/files/utilityanalysisgroupbehavior.pdf

- **Ali (1977), "Probability and Utility Estimates for Racetrack Bettors," Journal of Political Economy.** Headline claim: independently estimates a risk-loving representative-bettor utility from win-pool data and reaches the same conclusion as Weitzman. Takeaway: a preference for risk, not a belief error, is sufficient to generate the observed odds bias under the representative-agent assumption. URL: https://www.stat.berkeley.edu/~aldous/157/Papers/ali.pdf

- **Prospect theory bridge: Kahneman and Tversky (1979), Econometrica; Tversky and Kahneman (1992), Journal of Risk and Uncertainty.** Headline claim: people evaluate risky prospects through a nonlinear probability weighting function that OVERWEIGHTS small probabilities and underweights moderate-to-large ones (the inverse-S weighting curve), with the 1992 cumulative version estimating a curvature parameter near 0.61 for gains. Takeaway: probability weighting that overweights small-probability events predicts exactly the longshot overpricing seen in the FLB, and reframes the phenomenon as a belief-side (weighting) effect rather than a pure preference-for-variance effect. This is the conceptual hinge between family 1 and family 2. URL: https://en.wikipedia.org/wiki/Prospect_theory ; Barberis (2013) retrospective, NBER w18621: https://www.nber.org/system/files/working_papers/w18621/w18621.pdf

- **Snowberg and Wolfers (2010), "Explaining the Favorite-Longshot Bias: Is it Risk-Love or Misperceptions?," Journal of Political Economy 118(4): 723-746.** Headline claim: they devise a test that discriminates the two hypotheses by asking whether a model calibrated to SIMPLE win bets also prices COMPOUND/exotic bets (exactas, quinellas, trifectas) correctly. A risk-love model and a misperceptions model fit the win-bet data about equally well, but they make different predictions for the compound bets, which break the tie. Their conclusion: the evidence favors MISPERCEPTIONS of probability (prospect-theory-style probability weighting), not risk-love. Takeaway: within the racetrack literature, the most careful decomposition lands on the belief side. A belief-driven bias is more likely to persist in a retail-heavy venue and to vary with how "lottery-like" a contract feels, whereas a pure risk-love bias would be a stable structural constant. URLs: NBER w15923 https://www.nber.org/system/files/working_papers/w15923/w15923.pdf ; published abstract https://www.journals.uchicago.edu/doi/abs/10.1086/655844 ; IZA DP 4884 https://www.iza.org/en/publications/dp/4884

Disagreement flag: families 1 and 2 are observationally close on win-bet data alone. Snowberg-Wolfers is the cleanest attempt to separate them and it favors misperceptions, but this is a conclusion about HORSE RACING, where there is no professional market-maker quoting two-sided prices; it does not automatically transfer to an order-book venue like Kalshi.

---

## 2. Belief-based / cognitive explanations

These overlap with the prospect-theory weighting above but add distinct cognitive channels.

- **Probability misperception (overweighting small probabilities).** Covered via Tversky-Kahneman (1992) and endorsed by Snowberg-Wolfers (2010). Headline: bettors act on subjective probabilities that systematically exceed objective probabilities for rare events. Takeaway: the longshot end is where the weighting distortion is largest, so the bias should be concentrated in the lowest-price contracts. This is the prediction the Kalshi data (section 6) most directly confirms.

- **Certainty effect and the lottery preference.** From the same apparatus: people overpay for a shift away from impossibility (0 to small probability) and toward certainty (near-1 to 1). The longshot is the "buy a lottery ticket" side; the favorite is the "buy near-certainty" side. The asymmetry in how the two ends are weighted produces a bias strongest at BOTH extremes and weakest in the middle, a testable signature.

- **Overconfidence.** Traders who overestimate the precision of their private read take longshot positions they should not, and the marginal longshot buyer is disproportionately overconfident. Takeaway: overconfidence predicts the bias is larger where information is noisier and conviction is cheapest to manufacture (long-horizon, opinion-driven categories), aligning with the domain results in section 5.

- **Ottaviani and Sorensen, "The Favorite-Longshot Bias: An Overview of the Main Explanations" (survey chapter, in Hausch and Ziemba eds., Handbook of Sports and Lottery Markets).** Headline: catalogues the preference, misperception, and market-structure explanations and argues none alone is decisive across all datasets. Takeaway: the canonical agnostic taxonomy citation. URL: https://www.sciencedirect.com/science/article/abs/pii/B9780444507440500093

---

## 3. Market-structure explanations (insider / adverse-selection / supply-side)

This family relocates the cause from the bettor to the price-setter. It is the most relevant family for an order-book venue with a fee schedule.

- **Shin (1991, Economic Journal 101; 1992, EJ 102; 1993, EJ 103).** Headline: a monopolist bookmaker who knows that a fraction of order flow comes from unidentifiable insiders sets odds to protect against adverse selection. Because the insider's edge is proportionally LARGER on longshots, the bookmaker shades longshot odds the most, manufacturing the FLB as a supply-side response to information asymmetry. Shin (1993) derives the testable prediction that the implied margin rises with the number of competing outcomes. Takeaway: the bias is a rational adverse-selection premium, not a bettor error, and it should scale with the perceived insider threat and the number of outcomes. URL (Whelan exposition and re-estimation): https://www.karlwhelan.com/Papers/ShinzNov24.pdf

- **Hurley and McDonough (1995), "A Note on the Hayek Hypothesis and the Favorite-Longshot Bias in Parimutuel Betting," American Economic Review 85(4): 949-955.** Headline: in a parimutuel setting with transaction costs (the track takeout), the FLB can emerge even with mostly rational bettors; only a small share of speculative or misperceiving bettors is needed once the takeout is layered on. Takeaway: transaction costs are not just something the bias survives, they are part of the GENERATING mechanism, because the takeout interacts with a small behavioral wedge to produce a large measured bias at the longshot end.

- **Ottaviani and Sorensen (2010), "Noise, Information, and the Favorite-Longshot Bias in Parimutuel Predictions," American Economic Journal: Microeconomics 2(1): 58-85.** Headline: a model where the direction and size of the FLB are pinned down by the RATIO of private information to noise in order flow. When informative private signals dominate, classic FLB appears; when signals are pure noise, the bias shrinks, vanishes, or REVERSES. The bias is tied to observables: number of bettors, number of outcomes, amount of private information, recreational-participation level. Takeaway: the theory that most directly predicts WHEN the bias should appear and when it should die; it gives us our category and liquidity levers. URL: https://web.econ.ku.dk/sorensen/papers/niaflb.pdf

- **Green, Lee, and Rothschild (2020), "The Favorite-Longshot Midas," working paper (Wharton / SSRN 3271248).** Headline: the racetrack itself manufactures the bias by publishing morning-line predictions that overstate longshots and understate favorites, inducing naive bettors into a pattern the track taxes via the takeout. Cross-track variation in the FLB is PREDICTED by how much each track's published line overstates longshots, which identifies the SUPPLY side as causal. Takeaway: where a market-maker or platform controls the salient reference price, the bias can be a monetized product of the venue, not an artifact of trader psychology alone. The most aggressive supply-side claim and the most relevant cautionary note for interpreting a platform like Kalshi. URL: https://jacobslevycenter.wharton.upenn.edu/wp-content/uploads/2018/08/The-Favorite-Longshot-Midas.pdf

- **Cain, Law, and Peel (2003), Bulletin of Economic Research 55(3): 263-273.** Headline: tests the Shin insider mechanism across multiple sports and finds the predicted relationship between bookmaker margins and the longshot bias. Takeaway: empirical support that supply-side margin and the bias move together. URL: https://onlinelibrary.wiley.com/doi/abs/10.1111/1467-8586.00174

Disagreement flag: family 3 is in direct tension with families 1 and 2. If the bias is a supply-side adverse-selection premium (Shin) or a deliberately manufactured product (Midas), then it is a rational price of doing business, not a free lunch, and "exploiting" it means accepting the insider/adverse-selection risk it compensates for. This is the central interpretive risk for our study and must be addressed head-on: a longshot-fading strategy may simply be collecting an adverse-selection premium and will bleed exactly when an informed counterparty is on the other side.

---

## 4. Limits to arbitrage (why rational traders do not fully correct it)

Even if the bias is pure mispricing, rational capital may not erase it.

- **Shleifer and Vishny (1997), "The Limits of Arbitrage," Journal of Finance 52(1): 35-55.** Headline: real-world arbitrage requires capital and is risky; it is performed by a small number of specialized, undiversified agents, so capital constraints and the risk that mispricing widens before it corrects can leave anomalies standing, sometimes indefinitely, and worst exactly when prices diverge most. Takeaway: the canonical framing for why a documented mispricing can persist. For a longshot-fade the relevant frictions are bet-size caps, position limits, and the fact that capital is tied up until resolution with no marking-to-market relief. URL: https://onlinelibrary.wiley.com/doi/abs/10.1111/j.1540-6261.1997.tb03807.x

- **Asymmetric capital cost and the (1-p) downside of fading a longshot (structural; applies Shleifer-Vishny to our setting).** To correct an overpriced longshot priced at p, the arbitrageur must SELL it (take the favorite side), which on a binary $1-settled contract costs (1-p) of capital to put on and risks the full (1-p) if the longshot hits. The expected edge per dollar of capital is therefore small and the position is lumpy and illiquid until resolution. The capital cost of correcting the bias is highest precisely where the bias is largest (the longshot extreme), so the marginal arbitrageur's return on capital can be unattractive even when the percentage mispricing is large. This is the mechanical reason the bias survives at the extremes rather than the middle, and the single most important friction to model explicitly in our cost-and-capacity analysis.

- **Transaction costs, position limits, and bet-size caps (venue frictions).** Hurley-McDonough (section 3) shows the takeout is part of the generating mechanism; Shleifer-Vishny supplies the general principle that fixed costs plus per-trade frictions create a no-trade band around fair value. On a regulated venue, per-market position limits and per-account caps directly bound the capital an arbitrageur can deploy against any single mispriced contract, a hard capacity ceiling distinct from liquidity.

---

## 5. Decay conditions (when should the bias shrink or vanish?)

- **McLean and Pontiff (2016), "Does Academic Research Destroy Stock Return Predictability?," Journal of Finance 71(1): 5-32.** Headline: across 97 published predictors, portfolio returns are 26 percent lower OUT-OF-SAMPLE (post-discovery, pre-publication) and 58 percent lower POST-PUBLICATION, implying a large publication-driven decay attributable to arbitrageurs learning from the literature. Takeaway: a documented, well-known anomaly should be expected to decay materially once published and traded. For us this is the prior that any exploitable FLB edge will erode over the sample, and it motivates an explicit time-trend test. URL: https://onlinelibrary.wiley.com/doi/abs/10.1111/jofi.12365

- **Levitt (2004), "Why are Gambling Markets Organised so Differently from Financial Markets?," Economic Journal 114(495): 223-246.** Headline: bookmakers do not balance their books like market-makers; they set a price away from market-clearing and take a position, exploiting bettor biases (including the FLB). Takeaway: the bias magnitude is a function of the price-setting INSTITUTION. A venue whose mechanics let the price-setter exploit the bias shows a larger bias than an exchange that merely matches buyers and sellers, which predicts the Betfair result below. URL: https://onlinelibrary.wiley.com/doi/abs/10.1111/j.1468-0297.2004.00207.x

- **Betfair exchange vs traditional bookmaker (multiple sources).** Headline: betting exchanges run very tight overrounds (roughly 100.5 to 102 percent versus 110 percent for a fixed-odds bookmaker), and on Betfair the classic FLB shrinks toward zero, shows no clear monotone pattern, or REVERSES. Takeaway: removing the margin-setting intermediary and letting peers price each other collapses the bias, the strongest single piece of evidence that the FLB is a function of market structure and fee/margin regime rather than an immutable human preference. Sources: Timeform exchange education https://www.timeform.com/betting/betfair-exchange-education/favourites-and-longshots ; University of Reading in-play efficiency working paper https://www.reading.ac.uk/web/files/economics/emdp201920.pdf ; arXiv Betfair time-series analysis https://arxiv.org/pdf/2402.02623 ; Wikipedia overview https://en.wikipedia.org/wiki/Favourite-longshot_bias

- **Arbitrageur entry and market maturity.** Synthesizing Ottaviani-Sorensen (more informed flow relative to noise shrinks or reverses the bias), McLean-Pontiff (publication and arbitrageur learning erode anomalies), and the Betfair evidence (peer pricing collapses the bias): the FLB should shrink as a venue matures, gains liquidity, attracts professional/informed flow, and as the longshot-fade trade becomes crowded. Observable maturity proxies: rising volume per contract, tightening spreads, more two-sided depth, falling share of single-contract retail trades.

- **Domain and horizon dependence (modern prediction-market evidence).** Le (2026), "Decomposing Crowd Wisdom: Domain-Specific Calibration Dynamics in Prediction Markets," arXiv 2602.19520 (292 million trades across 327,000 binary contracts on Kalshi and Polymarket through 2025) finds the FLB-type compression toward 50 percent is overwhelmingly a LONG-HORIZON phenomenon: mean calibration slope rises from 0.99 within one hour of resolution to 1.32 beyond one month, so the bias largely resolves itself as contracts approach settlement. It is strongest in politics (persistent underconfidence), present in sports only at long horizons, opposite-signed in weather at short horizons (overconfidence), and near-absent in crypto/finance/entertainment. Large political trades amplify the bias on Kalshi (slope delta about 0.53) and the trade-size effect does NOT replicate on Polymarket. Takeaway: the bias is not a single number; it is concentrated by category and by horizon, which gives us our richest set of decay and heterogeneity tests. URL: https://arxiv.org/abs/2602.19520

---

## 6. The structural case for Kalshi specifically

Kalshi is a CFTC-regulated, retail-heavy, capital-limited (per-market position limits, no leverage, capital locked until resolution), fee-bearing order-book venue. Each attribute maps onto the theory above.

- **Regulated and order-book (not a balanced-book bookmaker).** By the Levitt logic this pushes the bias DOWN relative to a fixed-odds book, because Kalshi matches takers against makers rather than setting a price to exploit flow. But Kalshi is not a zero-margin peer exchange either: its taker fee is non-trivial and is highest in the middle of the price range, so the structure sits between the Betfair exchange (tiny bias) and the traditional book (large bias).

- **Fee structure (load-bearing for exploitability).** Kalshi charges an asymmetric two-tier fee: takers pay roughly 7 percent and makers roughly 1.75 percent of the per-contract expected-value term (a 4:1 ratio that subsidizes liquidity provision). The taker fee is approximately fee = ceil(0.07 x contracts x P x (1 - P)), so the per-contract fee PEAKS at P = 0.50 and falls symmetrically toward both extremes. This is the critical interaction with the FLB: the fee is LOW exactly at the longshot and favorite extremes where the bias is largest, so the fee does not mechanically kill an extreme-price edge the way a flat per-trade fee would. Exploitability therefore turns on the fee at the specific price bucket, not on an average fee. See [kalshi-microstructure-api-fees.md](kalshi-microstructure-api-fees.md) for the full fee treatment and the verification caveat.

- **Direct empirical anchor: Bürgi, Deng, and Whelan (2026), "Makers and Takers: The Economics of the Kalshi Prediction Market" (CEPR DP20631, GWU FORC 2026-001, SSRN 5502658).** Headline: using transaction-level data on over 300,000 contracts, prices are informative and grow more accurate toward close but display a clear FLB. Reported magnitudes: contracts at 5 cents win about 4.18 percent of the time; contracts at 95 cents win about 95.83 percent; contracts below 10 cents lose over 60 percent of money; contracts above 50 cents earn a small positive return. Takers lose about 32 percent on average; makers about 10 percent. Their preferred explanation is a calibration model with modest trader disagreement plus a small over-estimation of low probabilities, a belief-side story consistent with Snowberg-Wolfers. Takeaway: the bias is real on Kalshi, concentrated at the price extremes, and the favorite side carries a small POSITIVE gross return the low fee at that extreme may not fully erase, which is the precise seam our study must price net of fees and capacity. URLs: https://www.karlwhelan.com/Papers/Kalshi.pdf ; https://www2.gwu.edu/~forcpgm/2026-001.pdf ; https://cepr.org/publications/dp20631

- **Should it persist or decay over the platform's lifetime?** The theory points both ways; the honest answer is "real now, expected to decay." For persistence: the belief-side driver is durable in a retail-heavy population; the limits-to-arbitrage frictions (position caps, locked capital, the (1-p) cost of fading a longshot) are structural; and a Shin-style adverse-selection premium will not be arbitraged away at all. For decay: McLean-Pontiff publication erosion (the Whelan paper itself publicizes the edge), the Betfair/Ottaviani-Sorensen result that more informed and two-sided flow collapses the bias, and venue maturation toward exchange-like efficiency. Reconciliation: expect the bias to be largest early, in thin and retail-dominated categories, at long horizons, and at the price extremes, and to shrink over calendar time and as volume and professional participation rise.

---

## Design implications

Which mechanisms predict the bias is REAL and exploitable, versus an ARTIFACT or a fair premium:

- **Real and exploitable, at least transiently:** belief-side misperception / probability weighting (Snowberg-Wolfers, Tversky-Kahneman, Burgi-Deng-Whelan) plus limits-to-arbitrage frictions. Under this reading the edge is real but the calendar-time trend should be NEGATIVE.

- **Real but a fair premium, not a free lunch:** the Shin insider / adverse-selection models and the Hurley-McDonough takeout story. The measured edge compensates for adverse selection; a naive fade collects the premium in calm periods and gives it back to informed counterparties around resolution. The tell: returns to fading deteriorate when informed flow is most likely (close to resolution in information-rich categories, around news).

- **Largely an artifact of measurement or fees:** if the apparent edge disappears once the correct per-bucket fee, the (1-p) capital cost, realistic fills against thin books, and position caps are applied. The Kalshi fee being lowest at the extremes argues AGAINST a pure-fee artifact, but realistic slippage on thin longshot books could still account for much of it.

Observable signals IN OUR DATA that would indicate the bias is decaying or never exploitable (each is a concrete test for the report's "why it exists and when it decays" section):

1. **Calendar time trend.** Regress per-bucket mispricing (realized win rate minus price) on calendar time. A significantly negative slope is the McLean-Pontiff decay signature. Flat-or-rising would be evidence of a durable structural or adverse-selection premium.

2. **Liquidity dependence.** Interact the bias with per-contract volume, spread, and book depth. If the bias lives only in low-volume / wide-spread / thin-book contracts and vanishes in liquid ones, that is the Ottaviani-Sorensen and Betfair prediction and implies small realizable capacity even if the percentage edge is large.

3. **Category dependence.** Estimate the bias separately by category. Le (2026) predicts a strong bias in politics, a horizon-gated bias in sports, an opposite-signed effect in weather, near-none in crypto/finance. A uniform bias would point to a venue-wide structural cause; a category-patterned bias points to belief-side and information-ratio drivers.

4. **Horizon dependence.** Bucket by time-to-resolution. The compression is a long-horizon effect that largely resolves by the final hour. If our edge is concentrated at long horizons it carries more capital-lockup and adverse-selection risk; if it survives near close it is closer to a clean mispricing.

5. **Price-extreme concentration and the fee/capital seam.** Confirm the bias is concentrated at the lowest prices (longshot) and that the favorite side carries the small positive gross return Whelan reports, then test whether either survives the EXACT per-bucket taker (and maker) fee and the (1-p) capital cost. The extreme-only concentration plus Kalshi's fee being lowest at the extremes is what could keep a net edge alive; if the net edge is positive only where the book is too thin to fill, it is not exploitable at scale.

6. **Trade-size / participant-mix signal.** If the bias is amplified in large trades (as Le finds for Kalshi politics) or concentrated where the single-contract retail share is highest, that identifies the marginal biased participant and predicts the edge fades as professional, two-sided flow grows.

7. **Maker-vs-taker realizability.** Because maker fees are about 4x cheaper, test whether the net edge requires providing liquidity (resting maker orders at the favorite extreme) rather than crossing the spread as a taker. An edge that exists only for makers is real but capacity- and fill-constrained; an edge that survives taker fees is more robustly exploitable but rarer.

Kill-criterion framing: the FLB trade is NOT viable if, net of the correct per-bucket fee, realistic fills, and position caps, the strategy Sharpe does not clear the deflated-Sharpe bar, OR if the bias shows a strongly negative calendar trend projecting below break-even within the deployable horizon, OR if the realizable edge exists only in contracts too thin to absorb meaningful capital. Any one is sufficient to kill at the research stage rather than ship-then-fail.

---

## Sources accessed

**Confirmed via direct fetch (HTML rendered):**
- arXiv 2602.19520, "Decomposing Crowd Wisdom: Domain-Specific Calibration Dynamics in Prediction Markets" (title, author, and category/horizon/trade-size findings confirmed).
- Snowberg and Wolfers (2010) conclusion confirmed via the IZA DP 4884 landing page abstract.

**Confirmed via search-engine snippets (PDF bodies returned undecodable to the fetch parser; corroborated through multiple independent sources rather than full-text reads):**
- Burgi-Deng-Whelan Kalshi paper magnitudes (4.18 percent at 5c, 95.83 percent at 95c, sub-10c lose over 60 percent, takers about -32 percent vs makers about -10 percent), corroborated across the GWU, CEPR, SSRN, and karlwhelan.com listings.
- Kalshi fee formula (0.07 x C x P x (1-P) taker; 0.0175 maker) corroborated across multiple 2026-dated fee guides; see the microstructure note for the verification caveat.
- Green-Lee-Rothschild "Midas," Ottaviani-Sorensen (2010), Shin (1991/1992/1993), Weitzman (1965), Ali (1977), McLean-Pontiff (2016), Levitt (2004), Betfair tight-overround evidence.

**Not obtained in full text (cite from the published record, verify page-level quotes before publication):**
- Tversky-Kahneman (1992) curvature parameter (reported as about 0.61 for gains via secondary summaries; verify against the original before quoting).
- Exact page-level wording of Shin (1993) and Hurley-McDonough (1995).

> Verification caveat (project rule 6): every quantitative magnitude in section 6 (the Kalshi win rates, the fee coefficient) should be re-derived against our own transaction-level Kalshi pull before being stated as fact. The THEORY claims (sections 1 to 5) are robust to this caveat; the NUMBERS are pending in-data confirmation.
