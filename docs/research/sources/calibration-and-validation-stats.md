# Calibration Measurement and Honest Validation: Statistical Methods

> Source note for the Kalshi FLB methodology. Research date: 2026-06-15.
> Scope: the statistical methodology for (a) measuring calibration of Kalshi prices against realized binary outcomes, and (b) validating a trading strategy that exploits the FLB with honest multiple-testing correction and explicit costs. Formulas are plain text. Each method carries a primary citation, a one-line "how we use it," and a controversy flag where one applies.

Notation: a contract has market-implied probability p (its price in dollars, since a Kalshi YES contract pays $1 on resolution YES) and a realized binary outcome y in {0, 1}. There are N resolved contracts indexed by i. Phi is the standard normal CDF; Z = Phi-inverse is its quantile function.

---

## 1. Calibration measurement for binary forecasts

### 1.1 Reliability diagrams (calibration curves)
For each group of contracts sharing similar predicted probability, plot mean predicted probability (x) against observed YES frequency (y). Perfect calibration is the 45-degree line. Systematic deviation below the diagonal at high p and above it at low p is the visual signature of the FLB.
- Primary citation: Murphy and Winkler, "Reliability of Subjective Probability Forecasts of Precipitation and Temperature," JRSS Series C, 1977. Also the "attributes diagram" of DeGroot and Fienberg (1983).
- How we use it: the primary visual diagnostic of FLB, with one curve over the full sample for description and a separate curve fit on the training split only for the trading map (section 4).

### 1.2 Binning: equal-width vs equal-count, and bin count
- Equal-width: B bins of fixed width 1/B over [0, 1]. Simple and interpretable, but extreme-price bins hold few contracts, so their observed frequency is high-variance.
- Equal-count (quantile): B bins each holding the same number of contracts. Equalizes per-bin variance but makes bin widths uneven and the x-spacing data-dependent.
- Bin count B: larger B is more granular and lower-bias but raises per-bin variance; smaller B is stable but can mask local miscalibration. This bias-variance tradeoff is inherent to all binned calibration estimates.
- How we use it: equal-count bins as the primary diagram (so longshot bins carry enough realized YES counts), equal-width as a robustness cross-check; report B in {10, 15, 20} to show bin-count insensitivity rather than picking one B.

### 1.3 Nonparametric calibration estimates: isotonic regression and LOESS
- Isotonic regression fits a monotone-nondecreasing step function from price to observed frequency via pool-adjacent-violators (PAVA); minimizes squared error (equivalently Brier loss on the fitting set) subject to monotonicity, an adaptive data-driven binning. Primary citation: Zadrozny and Elkan, KDD 2002; PAVA from Ayer et al. (1955).
- LOESS / lowess fits a smooth (not necessarily monotone) curve by local weighted regression of y on p. Primary citation: Cleveland, JASA 1979.
- How we use it: isotonic regression is the trading calibration map (monotone is the right inductive bias for FLB and it directly minimizes Brier loss); a lowess curve overlays the reliability diagram as an assumption-light description that does not impose monotonicity, so a non-monotone kink is visible.
- Monotonicity caveat: isotonic is only appropriate when the underlying diagram is monotone; if FLB reverses locally, isotonic flattens that region. lowess and the binned diagram guard against silently imposing a monotone shape that is not there.

### 1.4 Expected Calibration Error (ECE) and Maximum Calibration Error (MCE), and their flaws
With B bins, bin b holds n_b contracts with mean predicted probability conf_b and observed YES frequency acc_b:
- ECE = sum_b (n_b / N) * | acc_b - conf_b |
- MCE = max_b | acc_b - conf_b |
- Primary citations: Naeini, Cooper, Hauskrecht (BBQ), AAAI 2015; popularized by Guo et al., ICML 2017.
- Controversies (we treat ECE as descriptive only, never the headline test): bin-count sensitivity and bias (Roelofs et al., AISTATS 2022, show binned ECE can systematically over- or under-estimate true calibration error, most strongly biased for well-calibrated models); ECE is a biased estimator (Kumar, Liang, Ma, NeurIPS 2019, show plug-in binned ECE has bias of order B/n accumulating across bins, and give a debiased estimator).
- How we use it: ECE and MCE reported as descriptive summaries across several bin counts with the caveat above. The formal calibration verdict rests on section 2's tests and section 3's Wilson intervals, not on a single ECE value.

---

## 2. Brier score, its decomposition, and formal calibration tests

### 2.1 Brier score
- BS = (1/N) * sum_i (p_i - y_i)^2. Lower is better. Primary citation: Brier, Monthly Weather Review, 1950.

### 2.2 Murphy (1973) decomposition and DeGroot-Fienberg (1983)
Group into K bins by predicted probability; bin k has n_k contracts, mean prediction p_k_bar, observed frequency o_k_bar; o_bar is the overall base rate.
- BS = REL - RES + UNC, where
- Reliability REL = (1/N) * sum_k n_k * (p_k_bar - o_k_bar)^2   (calibration error, want small)
- Resolution RES = (1/N) * sum_k n_k * (o_k_bar - o_bar)^2   (discrimination, want large)
- Uncertainty UNC = o_bar * (1 - o_bar)   (irreducible base-rate variance)
- Primary citation: Murphy, Journal of Applied Meteorology, 1973; refinement DeGroot and Fienberg, The Statistician, 1983.
- How we use it: REL is our decomposition-based scalar calibration-error summary (complementing ECE); RES quantifies how much price actually discriminates YES from NO; UNC minus BS measures skill over the base rate. Reported on the full sample and per test fold.

### 2.3 Spiegelhalter (1986) z-test
A formal test of "the forecasts are calibrated," using that under calibration E[(y_i - p_i)] = 0:
- Z = ( sum_i (y_i - p_i) * (1 - 2 p_i) ) / sqrt( sum_i (1 - 2 p_i)^2 * p_i * (1 - p_i) )
Under the null Z is approximately standard normal; |Z| > 1.96 rejects calibration at 5 percent.
- Primary citation: Spiegelhalter, Statistics in Medicine 5(5):421-433, 1986.
- How we use it: the single primary global calibration test on the full resolved sample and per test fold. It needs no binning, sidestepping the bin-count critique that undermines ECE and Hosmer-Lemeshow.

### 2.4 Hosmer-Lemeshow test and its weaknesses
Group into G bins (classically deciles); with O_g observed YES, E_g expected, n_g per bin:
- H = sum_g ( (O_g - E_g)^2 / ( E_g * (1 - E_g / n_g) ) ), compared to chi-square with G - 2 df.
- Primary citation: Hosmer and Lemeshow, Comm. in Statistics, 1980.
- Controversies (flag): the statistic depends on the arbitrary G and grouping rule (same data can pass or fail by changing G); low power in small samples and, conversely, rejects practically irrelevant miscalibration in large samples (Paul, Pennell, Lemeshow, Statistics in Medicine, 2013).
- How we use it: a secondary, traditional cross-check at G in {10, 20}, explicitly subordinate to the Spiegelhalter z-test.

### 2.5 Per-bin binomial test
Within a bin holding n contracts at mean price p with Y observed YES, test the null that the true YES rate equals p via an exact binomial test on Y ~ Binomial(n, p). Localizes miscalibration to specific price bands.
- How we use it: per-band evidence pinpointing which price ranges are mispriced, informing which FLB strategy variants are worth testing. Paired with a Wilson interval (section 3) and a multiplicity correction across bins (section 6) when read jointly.

---

## 3. Confidence intervals for a binomial proportion (per calibration bin)

Each bin yields a YES count Y out of n, so observed frequency p_hat = Y/n is a binomial proportion needing an interval. Acute for FLB: longshot bins have extreme true p and small realized YES counts, the regime where the textbook interval is worst.

Why Wald fails: p_hat plus/minus z * sqrt(p_hat (1 - p_hat) / n) has erratic coverage far below nominal for small n and p near 0 or 1, and degenerates to zero width when Y = 0 or Y = n (exactly the longshot case). Primary citation: Brown, Cai, DasGupta, "Interval Estimation for a Binomial Proportion," Statistical Science 16(2):101-133, 2001 (recommend Wilson or Jeffreys for small n, Agresti-Coull for larger n).

Better intervals (z = the 1 - alpha/2 normal quantile, e.g. 1.96):
- Wilson score interval (primary):
  - center = ( p_hat + z^2/(2n) ) / ( 1 + z^2/n )
  - half_width = ( z / (1 + z^2/n) ) * sqrt( p_hat (1 - p_hat)/n + z^2/(4 n^2) )
  - interval = center plus/minus half_width
  - Never leaves [0, 1], stays sensible at Y = 0 or n, the inversion of the score test. Primary citation: Wilson, JASA 1927.
- Agresti-Coull: add z^2/2 successes and z^2/2 failures, p_tilde = (Y + z^2/2)/(n + z^2), apply Wald around p_tilde with n + z^2. Primary citation: Agresti and Coull, The American Statistician, 1998.
- Clopper-Pearson (exact): inverts the binomial CDF via Beta quantiles; guarantees at least nominal coverage but conservative. Primary citation: Clopper and Pearson, Biometrika, 1934.
- Jeffreys: Beta(Y + 1/2, n - Y + 1/2) posterior quantiles; good average coverage, handles extremes.
- How we use it: Wilson score intervals on every bin's observed YES frequency, as error bars on the reliability diagram; Clopper-Pearson reported alongside for the most extreme longshot bins as a conservative guarantee. Wilson is what keeps the longshot error bars honest (no zero-width or out-of-range artifacts).

---

## 4. Walk-forward / strict out-of-sample design for event-resolved data

Kalshi contracts resolve at heterogeneous calendar times rather than producing one continuous return series, so the temporal design is built around resolution timestamps, not a fixed bar grid.

Temporal split and windows. Order all contracts by resolution time. The calibration map and any strategy parameters are estimated on an in-time training window and applied to a strictly later test window.
- Anchored (expanding): fixed training start, growing window. Uses all history; appropriate when the FLB relationship is assumed stable.
- Rolling (sliding): fixed-length window moving forward. Appropriate if mispricing dynamics drift. Anchored primary, rolling as a stability check.

Purge and embargo analogues. Because a contract's label is only known at its settlement time, the train/test boundary must respect event timing:
- Purge: remove from training any contract whose resolution time falls inside the test window's span, so no contract still unresolved at the train cutoff (but resolving during the test period) leaks future information.
- Embargo: after each test window, exclude a short buffer of subsequently-resolving contracts from the next training set, to break residual dependence between contracts sharing a common event (multiple markets on the same election or economic release).
- Primary citation: Lopez de Prado, Advances in Financial Machine Learning, Wiley 2018 (purged k-fold, embargo, combinatorial purged cross-validation). CPCV generates many purged train/test partitions for multiple out-of-sample paths.

The specific leakage risk. Fitting the calibration map (isotonic or lowess) on the full sample and then trading on it uses the test outcomes to build the very map that decides the trades, inflating the apparent edge. The map must be fit on the training split only and applied unchanged to the test split; any re-fit happens only as the walk-forward boundary advances and only on data strictly prior to each test window.

Aligning resolution timestamps. A contract is treated as known-resolved only after its official settlement timestamp. Entries use only information available at entry (the prevailing price and the training-fitted map); profit and loss is booked at settlement. When ordering events, sort by settlement time; when purging, compare the test window's [entry, settlement] span against each training contract's span. This guarantees no contract contributes to a decision before it could have been known and no outcome contributes to a map before it occurred.

How we use it: anchored walk-forward with purge and embargo on settlement timestamps; calibration map and FLB thresholds re-estimated only on strictly prior data at each step; CPCV used to produce multiple out-of-sample paths for the Sharpe-based tests in section 5.

---

## 5. Deflated Sharpe Ratio and Probabilistic Sharpe Ratio

Let SR_hat be the observed (non-annualized, per-period) Sharpe over T observations, with sample skewness gamma_3 and kurtosis gamma_4 (gamma_4 = 3 for normal).

### 5.1 Probabilistic Sharpe Ratio (Bailey and Lopez de Prado, 2012)
- PSR(SR_0) = Phi( ( (SR_hat - SR_0) * sqrt(T - 1) ) / sqrt( 1 - gamma_3 * SR_hat + ((gamma_4 - 1)/4) * SR_hat^2 ) )
Negative skew and excess kurtosis enlarge the denominator, lowering the probability, correctly penalizing fat left tails. Primary citation: Bailey and Lopez de Prado, "The Sharpe Ratio Efficient Frontier," Journal of Risk, 2012.

### 5.2 Minimum Track Record Length
- MinTRL = 1 + ( 1 - gamma_3 * SR_hat + ((gamma_4 - 1)/4) * SR_hat^2 ) * ( Z(alpha) / (SR_hat - SR_0) )^2
The smallest T at which SR_hat is statistically greater than SR_0 at confidence alpha.

### 5.3 Deflated Sharpe Ratio and the False Strategy Theorem (Bailey and Lopez de Prado, 2014)
The DSR is the PSR evaluated against a benchmark SR_0 equal to the expected maximum Sharpe under the null of no skill across N independent trials. With V[SR_n] the cross-sectional variance of the trial Sharpe ratios and gamma_E the Euler-Mascheroni constant (about 0.5772):
- SR_0 = sqrt( V[SR_n] ) * ( (1 - gamma_E) * Z(1 - 1/N) + gamma_E * Z(1 - 1/(N * e)) )
- DSR = PSR(SR_0)
Searching over N variants inflates the best observed Sharpe even with no real edge, so the benchmark is raised to the level the best-of-N reaches by chance. Primary citation: Bailey and Lopez de Prado, "The Deflated Sharpe Ratio," Journal of Portfolio Management, 2014.

Worked example (SR_hat = 1.5, T = 60, skew = -0.5, kurt = 5, N = 30, V[SR] = 0.4): SR_0 about 1.19, numerator (1.5 - 1.19) * sqrt(59) about 2.36, denominator about 1.49, DSR = Phi(1.58) about 0.94. Note: the pit-backtest implementation (analytics/sharpe.py, ADR 0013) pins the canonical Bailey-LdP 2014 example to DSR = 0.766 using the published inverse-normal quantiles; the 0.94 figure here used approximate quantiles. We will reuse the repo's pinned implementation, not re-derive, and adopt its convention (SR_hat in the non-normality denominator).

How we use it: DSR is the headline single-strategy honesty metric, computed via the repo's analytics/sharpe.py. N is the actual count of FLB variants explored and V[SR_n] is the realized cross-sectional variance of those variants' Sharpes, so the benchmark reflects our true search effort.

---

## 6. White's Reality Check, Hansen's SPA, and stepwise multiple testing

These bootstrap procedures correct for data snooping across a family of strategy variants: does the best FLB variant beat a benchmark after accounting for having picked the best of many?

Setup. For each variant k = 1..m, let f_{k,t} be its per-period performance relative to a benchmark at time t over T periods, with mean f_bar_k = (1/T) sum_t f_{k,t}.

### 6.1 White's Reality Check (White, 2000)
- Null: max_k E[f_k] <= 0 (the best variant has no superior performance over the benchmark).
- Statistic: V = max_k ( sqrt(T) * f_bar_k ).
- Bootstrap: resample the time series with the stationary bootstrap of Politis and Romano (1994), which draws geometric-length blocks to preserve serial dependence while keeping the resampled series stationary; recompute the centered statistic on each resample to build the null distribution; the p-value is the fraction of bootstrap maxima exceeding V.
- Primary citations: White, Econometrica 68:1097-1126, 2000; Politis and Romano, JASA 89:1303-1313, 1994.

### 6.2 Hansen's Superior Predictive Ability test (Hansen, 2005)
Improves on the Reality Check by (a) studentizing each f_bar_k by its own standard deviation before the max (so a single high-variance variant cannot dominate), and (b) using a sample-dependent null that omits detectably-inferior variants (so adding obviously bad variants no longer destroys power; the Reality Check's least-favorable configuration makes it conservative).
- Statistic: T_SPA = max_k ( sqrt(T) * f_bar_k / s_k ), s_k the bootstrap std dev of f_bar_k; same stationary-bootstrap p-value.
- Primary citation: Hansen, Journal of Business and Economic Statistics 23:365-380, 2005.

### 6.3 Stepwise multiple testing: Romano-Wolf StepM and Hansen-Lunde-Nason MCS
The Reality Check and SPA give one verdict on the single best variant. To identify all variants beating the benchmark while controlling familywise error:
- Romano-Wolf StepM: reject the most significant variants, recompute the bootstrap critical value on the remainder, repeat; each step controls FWER but rejects more true outperformers. Primary citation: Romano and Wolf, Econometrica 73:1237-1282, 2005.
- Model Confidence Set: returns the set of variants statistically indistinguishable from the best at a confidence level, eliminating inferior variants stepwise. Primary citation: Hansen, Lunde, Nason, Econometrica 79:453-497, 2011.

How to apply to the FLB family. Enumerate the variant family explicitly: price-band thresholds (buy favorites priced above 0.80, 0.85, 0.90; fade longshots priced below 0.05, 0.10, 0.15), side (buy-favorite vs sell-longshot), and sizing rules (flat, Kelly-fraction, edge-proportional). For each variant compute the net-of-cost per-period excess return series f_{k,t} on the out-of-sample walk-forward paths. Run SPA (primary) and the Reality Check (cross-check) with the stationary bootstrap, block length by the Politis-White automatic procedure (Politis and White, Econometric Reviews 2004, corrected Patton-Politis-White 2009; this is the selector already ported in the repo's analytics/bootstrap.py). Credit a claimed FLB edge only if the best variant's SPA p-value clears the threshold; StepM or MCS then reports which specific variants survive.

When to prefer which (controversy flag): SPA is generally more powerful and far less sensitive to poor-variant inclusion, so it is primary; the Reality Check is reported as a conservative, widely-recognized cross-check. SPA's power gain depends on a consistent estimate of which variants are poor; with very few periods T this recentering is noisy, so report both and treat agreement as the strong result.

DSR contrast: DSR corrects for selection via the expected maximum Sharpe under N independent trials (an analytic order-statistic adjustment using V[SR_n]); the Reality Check and SPA bootstrap the joint distribution of the entire rule universe, capturing dependence among correlated variants that DSR's independence assumption ignores. They are complementary: DSR is cheap and needs only summary statistics but assumes independence; the bootstrap tests are faithful to correlated, non-normal, serially dependent returns but need the full per-variant return panel. Require the edge to survive both.

---

## 7. Capacity analysis

Capacity is the largest deployable size before impact and limits erode the edge to zero. Three inputs bound it on Kalshi: order-book depth at the contract's price levels, traded volume per market, and Kalshi's position limits per market.

Estimation approach:
- Depth-limited fill: cap each entry at a fraction phi (e.g. 0.10 to 0.25) of displayed size at the target price level, so a fill walks the book only modestly. Contracts where desired size exceeds phi times displayed depth are partially filled at the cap or skipped.
- Volume-limited fill (participation rate): cap cumulative position at a fraction of recent average daily volume (ADV). Square-root impact for crossing more depth: impact about Y * sigma * sqrt(Q / V), with Q executed quantity, V daily volume, sigma price volatility, Y of order 1. Primary citation: Almgren, Thum, Hauptmann, Li, "Direct Estimation of Equity Market Impact," Risk, 2005.
- Position-limit cap: hard-cap per-market exposure at Kalshi's contract position limit, often the binding constraint on thin markets.

Folding capacity into net-of-cost return. The binding cap C_i for contract i is min(depth cap, volume cap, position limit). Size each trade at min(desired, C_i). Net return uses the realized fill quantity at the size-adjusted average price including square-root impact and Kalshi fees and any bid-ask crossing cost. Report the capacity curve: net annualized return and net Sharpe as a function of deployed capital; define the capacity ceiling as the capital at which net Sharpe falls below the DSR/SPA significance threshold. Re-run the section 6 tests at the capacity-constrained size, since an edge that survives at $100 but not at the capacity ceiling is not investable.

How we use it: every reported net-of-cost result is computed at sizes respecting min(depth cap, volume cap, position limit), and the headline edge claim is the one that survives DSR and SPA at the capacity-constrained size, not at infinitesimal size.

---

## Design implications: the end-to-end statistical pipeline, in order

1. Assemble the resolved-contract panel. Per contract record entry price p, realized outcome y, entry timestamp, settlement timestamp. Sort by settlement time. Treat a contract as known-resolved only after settlement.
2. Describe calibration on the full sample (description only, never used for trading). Reliability diagram with equal-count bins (B in {10, 15, 20}) and Wilson error bars; overlay lowess and isotonic fits. Report ECE and MCE across all three B with the bias caveat.
3. Run formal calibration tests on the full sample. Spiegelhalter z-test primary; Murphy decomposition (REL, RES, UNC); Hosmer-Lemeshow at G in {10, 20} as a subordinate cross-check; per-bin binomial tests to localize the FLB band.
4. Set up the walk-forward. Anchored expanding windows (rolling as a stability check) with purge and embargo on settlement timestamps. Fit the isotonic map and FLB thresholds on strictly prior data only at each step; use CPCV for multiple out-of-sample paths.
5. Define the strategy variant family explicitly and freeze the count N before looking at out-of-sample results.
6. Apply capacity constraints to every variant's fills. Size at min(depth cap, volume cap, position limit); price in square-root impact plus Kalshi fees; produce net-of-cost per-period return series on the out-of-sample paths.
7. Single-strategy honesty: compute DSR on the chosen variant with N = true variant count and V[SR_n] = realized cross-sectional Sharpe variance; report PSR and MinTRL alongside.
8. Family-level data-snooping control: run Hansen SPA (primary) and White Reality Check (cross-check) with the stationary bootstrap, block length by Politis-White; then Romano-Wolf StepM or MCS to identify which variants survive.
9. Capacity curve and final verdict. Plot net Sharpe vs deployed capital; define the capacity ceiling as the capital at which the edge fails the DSR/SPA threshold. Credit an FLB edge only if it survives DSR and SPA at the capacity-constrained size, with miscalibration independently confirmed by the Spiegelhalter test in step 3.

This ordering enforces the key discipline: calibration is measured and tested before any trading rule is fit; the calibration map and thresholds are fit out-of-sample only; multiple-testing correction (DSR analytically, SPA/Reality Check by bootstrap) is applied to the full declared variant family; and the surviving edge must clear the bar at realistic, capacity-constrained size.

---

## Sources

- Murphy and Winkler 1977 (JRSS C); Murphy 1973 (J. Applied Meteorology); DeGroot and Fienberg 1983 (The Statistician).
- Zadrozny and Elkan 2002 (KDD): https://dl.acm.org/doi/10.1145/775047.775151 ; Cleveland 1979 (JASA): https://www.tandfonline.com/doi/abs/10.1080/01621459.1979.10481038
- Naeini et al. 2015 (AAAI): https://ojs.aaai.org/index.php/AAAI/article/view/9602 ; Guo et al. 2017 (ICML): https://arxiv.org/abs/1706.04599 ; Roelofs et al. 2022 (AISTATS): https://arxiv.org/abs/2012.08668 ; Kumar et al. 2019 (NeurIPS): https://arxiv.org/abs/1909.10155
- Brier 1950 (MWR); Spiegelhalter 1986 (Statistics in Medicine): https://onlinelibrary.wiley.com/doi/abs/10.1002/sim.4780050506 ; Hosmer-Lemeshow 1980; Paul-Pennell-Lemeshow 2013: https://onlinelibrary.wiley.com/doi/abs/10.1002/sim.5525
- Brown, Cai, DasGupta 2001 (Statistical Science): https://projecteuclid.org/journals/statistical-science/volume-16/issue-2/Interval-Estimation-for-a-Binomial-Proportion/10.1214/ss/1009213286.full ; Wilson 1927 (JASA); Agresti-Coull 1998; Clopper-Pearson 1934 (Biometrika)
- Lopez de Prado 2018, Advances in Financial Machine Learning
- Bailey and Lopez de Prado 2012 (J. Risk): https://papers.ssrn.com/sol3/papers.cfm?abstract_id=1821643 ; 2014 (JPM): https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2460551
- White 2000 (Econometrica): https://onlinelibrary.wiley.com/doi/abs/10.1111/1468-0262.00152 ; Politis-Romano 1994 (JASA): https://www.tandfonline.com/doi/abs/10.1080/01621459.1994.10476870 ; Hansen 2005 (JBES): https://www.tandfonline.com/doi/abs/10.1198/073500105000000063 ; Romano-Wolf 2005 (Econometrica); Hansen-Lunde-Nason 2011 (Econometrica) MCS
- Politis-White 2004 (Econometric Reviews), Patton-Politis-White 2009 correction; Almgren et al. 2005 (Risk): https://www.cis.upenn.edu/~mkearns/finread/costestim.pdf
