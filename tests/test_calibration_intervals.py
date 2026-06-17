"""Tests for the confidence-interval helpers, against hand-computed values.

Each interval method is checked against a value derived by hand (documented in
the test) or against an exact closed form, never against the implementation
itself. The cluster-robust estimators are checked against their analytic
singleton-cluster limits.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from kalshi_flb.calibration.intervals import (
    clopper_pearson,
    cluster_bootstrap_mean_ci,
    cluster_bootstrap_mean_lower_bound,
    cluster_robust_mean_ci,
    cluster_robust_mean_lower_bound,
    cluster_robust_proportion,
    wilson_from_phat,
    wilson_interval,
    wilson_interval_clustered,
    wilson_lower_bound,
    wilson_lower_bound_clustered,
    z_for_confidence,
    z_for_one_sided,
)


def test_z_for_confidence_matches_known_quantiles() -> None:
    assert z_for_confidence(0.95) == pytest.approx(1.959963985, abs=1e-6)
    assert z_for_confidence(0.90) == pytest.approx(1.644853627, abs=1e-6)


def test_wilson_50_of_100_symmetric_about_half() -> None:
    # p_hat = 0.5 is symmetric, so the interval is centred on 0.5.
    lo, hi = wilson_interval(50, 100)
    assert (lo + hi) / 2 == pytest.approx(0.5, abs=1e-9)
    # Published Wilson value for 50/100 at 95 percent: (0.4038, 0.5962).
    assert lo == pytest.approx(0.4038, abs=1e-3)
    assert hi == pytest.approx(0.5962, abs=1e-3)


def test_wilson_10_of_20_literature_value() -> None:
    # Standard Wilson reference for 10/20 at 95 percent: (0.299, 0.701).
    # Center = 0.5 by symmetry; half = (z/denom)*sqrt(0.25/20 + z^2/1600) with
    # z = 1.959964 gives the exact (0.2992980, 0.7007020).
    lo, hi = wilson_interval(10, 20)
    assert (lo, hi) == pytest.approx((0.299, 0.701), abs=1e-3)  # literature anchor
    assert lo == pytest.approx(0.2992980, abs=1e-6)
    assert hi == pytest.approx(0.7007020, abs=1e-6)


def test_wilson_zero_successes_has_zero_lower_no_negative_width() -> None:
    # k = 0 is exactly where Wald degenerates to zero width; Wilson must not.
    lo, hi = wilson_interval(0, 30)
    assert lo == 0.0
    assert 0.0 < hi < 1.0


def test_wilson_from_phat_accepts_fractional_effective_n() -> None:
    # Fractional n (the clustering reduction) must not raise and must widen
    # relative to the same p_hat at a larger n.
    narrow = wilson_from_phat(0.5, 100.0)
    wide = wilson_from_phat(0.5, 25.0)
    assert (wide[1] - wide[0]) > (narrow[1] - narrow[0])


def test_wilson_input_validation() -> None:
    with pytest.raises(ValueError):
        wilson_interval(5, 0)
    with pytest.raises(ValueError):
        wilson_interval(11, 10)


def test_clopper_pearson_zero_successes_exact_upper() -> None:
    # Exact upper bound for k=0, n=10 at 95 percent two-sided:
    # solve (1-p)^n = alpha/2  ->  p = 1 - 0.025^(1/10) = 0.30850.
    lo, hi = clopper_pearson(0, 10)
    assert lo == 0.0
    assert hi == pytest.approx(1.0 - 0.025 ** (1.0 / 10.0), abs=1e-6)
    assert hi == pytest.approx(0.308495, abs=1e-5)


def test_clopper_pearson_all_successes_exact_lower() -> None:
    # Exact lower bound for k=n=10: p = 0.025^(1/10) = 0.69150.
    lo, hi = clopper_pearson(10, 10)
    assert hi == 1.0
    assert lo == pytest.approx(0.025 ** (1.0 / 10.0), abs=1e-6)
    assert lo == pytest.approx(0.691505, abs=1e-5)


def test_clopper_pearson_wider_than_wilson_at_extreme() -> None:
    # Clopper-Pearson is the conservative (wider) interval at the extremes.
    w_lo, w_hi = wilson_interval(0, 30)
    cp_lo, cp_hi = clopper_pearson(0, 30)
    assert cp_hi >= w_hi


def test_cluster_proportion_singletons_give_effective_n_minus_one() -> None:
    # With singleton clusters the ratio-estimator variance reduces to
    # (n/(n-1)) * p(1-p)/n, so effective_n = n - 1 exactly (derivation in the
    # module docstring / the brief's source note).
    y = [1, 0, 1, 1, 0, 0, 1, 0]
    events = list(range(len(y)))  # every contract its own event
    cp = cluster_robust_proportion(y, events)
    assert cp.n_obs == 8
    assert cp.n_clusters == 8
    assert cp.effective_n == pytest.approx(7.0, abs=1e-9)
    assert cp.inflated is False


def test_cluster_proportion_perfectly_correlated_clusters() -> None:
    # Two events, each fully internally consistent: y=[1,1,0,0], events=[A,A,B,B].
    # p_hat=0.5, ss = (2-1)^2 + (0-1)^2 = 2, var = (2/1)*2/16 = 0.25,
    # effective_n = 0.25/0.25 = 1.0 (each event contributes ~one independent bit).
    cp = cluster_robust_proportion([1, 1, 0, 0], ["A", "A", "B", "B"])
    assert cp.p_hat == 0.5
    assert cp.var_robust == pytest.approx(0.25, abs=1e-12)
    assert cp.effective_n == pytest.approx(1.0, abs=1e-9)


def test_cluster_proportion_negative_within_event_inflates_effective_n() -> None:
    # Mutually-exclusive siblings (size-2 events, mostly split): the negative
    # within-event correlation reduces variance below the binomial, so
    # effective_n exceeds n_obs and is flagged inflated.
    # y=[1,0,1,0,1,0,0,0], events A,A,B,B,C,C,D,D. p_hat=3/8=0.375. Cluster
    # sums [1,1,1,0]; ss = 3*(1-0.75)^2 + (0-0.75)^2 = 0.75;
    # var = (4/3)*0.75/64 = 0.015625; effective_n = 0.234375/0.015625 = 15.0.
    y = [1, 0, 1, 0, 1, 0, 0, 0]
    events = ["A", "A", "B", "B", "C", "C", "D", "D"]
    cp = cluster_robust_proportion(y, events)
    assert cp.p_hat == pytest.approx(0.375, abs=1e-12)
    assert cp.var_robust == pytest.approx(0.015625, abs=1e-12)
    assert cp.effective_n == pytest.approx(15.0, abs=1e-9)
    assert cp.effective_n > cp.n_obs
    assert cp.inflated is True


def test_cluster_proportion_requires_two_clusters() -> None:
    with pytest.raises(ValueError):
        cluster_robust_proportion([1, 0, 1], ["A", "A", "A"])


def test_wilson_clustered_widens_vs_independent_when_positively_correlated() -> None:
    # Positively-correlated clusters (each event all-YES or all-NO) reduce the
    # effective N, so the clustered interval is wider than the naive one.
    y = [1, 1, 1, 0, 0, 0, 1, 1, 1, 0, 0, 0]
    events = ["A", "A", "A", "B", "B", "B", "C", "C", "C", "D", "D", "D"]
    naive = wilson_interval(sum(y), len(y))
    clustered = wilson_interval_clustered(y, events)
    assert (clustered[1] - clustered[0]) > (naive[1] - naive[0])


def test_cluster_robust_mean_singletons_match_ordinary_sem() -> None:
    # With singleton clusters the cluster-robust SE equals the ordinary
    # standard error of the mean with ddof=1.
    rng = np.random.default_rng(7)
    x = rng.normal(size=50).tolist()
    events = list(range(len(x)))
    mi = cluster_robust_mean_ci(x, events)
    expected_se = float(np.std(x, ddof=1)) / math.sqrt(len(x))
    assert mi.se == pytest.approx(expected_se, rel=1e-9)
    assert mi.mean == pytest.approx(float(np.mean(x)), rel=1e-12)


def test_cluster_bootstrap_reproducible_and_brackets_mean() -> None:
    rng = np.random.default_rng(3)
    x = rng.normal(loc=0.2, size=60).tolist()
    events = [i // 3 for i in range(60)]  # 20 events of 3
    a = cluster_bootstrap_mean_ci(x, events, n_resamples=2000, seed=11)
    b = cluster_bootstrap_mean_ci(x, events, n_resamples=2000, seed=11)
    assert a.lo == b.lo and a.hi == b.hi  # deterministic under a fixed seed
    assert a.lo < a.mean < a.hi


def test_cluster_bootstrap_close_to_robust_ci_for_singletons() -> None:
    rng = np.random.default_rng(5)
    x = rng.normal(loc=1.0, scale=2.0, size=400).tolist()
    events = list(range(len(x)))
    robust = cluster_robust_mean_ci(x, events)
    boot = cluster_bootstrap_mean_ci(x, events, n_resamples=4000, seed=1)
    # The two CIs agree to within sampling noise on iid data.
    assert boot.lo == pytest.approx(robust.lo, abs=0.15)
    assert boot.hi == pytest.approx(robust.hi, abs=0.15)


# --- One-sided lower bounds: the kill-gate criterion-1 convention ------------


def test_z_for_one_sided_is_not_the_two_sided_z() -> None:
    assert z_for_one_sided(0.95) == pytest.approx(1.644853627, abs=1e-6)
    # The one-sided z is strictly below the two-sided z at the same confidence.
    assert z_for_one_sided(0.95) < z_for_confidence(0.95)


def test_wilson_lower_bound_uses_one_sided_z() -> None:
    # One-sided 95 percent LCB for 50/100: center 0.5, half with z=1.644854:
    # half = (z/denom)*sqrt(0.25/100 + z^2/4e4) -> lo = 0.4188478.
    lb = wilson_lower_bound(50, 100, 0.95)
    assert lb == pytest.approx(0.4188478, abs=1e-6)
    # And it is HIGHER (less conservative) than the two-sided 95 percent lower
    # endpoint, because 1.645 < 1.96.
    assert lb > wilson_interval(50, 100)[0]


def test_wilson_lower_bound_clustered_reduces_with_positive_clustering() -> None:
    # Positively-correlated events lower the effective N, so the clustered
    # one-sided lower bound is BELOW the unclustered one-sided lower bound.
    y = [1, 1, 1, 0, 0, 0, 1, 1, 1, 0, 0, 0]
    events = ["A", "A", "A", "B", "B", "B", "C", "C", "C", "D", "D", "D"]
    plain = wilson_lower_bound(sum(y), len(y), 0.95)
    clustered = wilson_lower_bound_clustered(y, events, 0.95)
    assert clustered < plain


def test_cluster_robust_mean_lower_bound_matches_one_sided_formula() -> None:
    rng = np.random.default_rng(9)
    x = rng.normal(loc=0.3, size=80).tolist()
    events = list(range(len(x)))
    mi = cluster_robust_mean_ci(x, events)
    expected = mi.mean - z_for_one_sided(0.95) * mi.se
    assert cluster_robust_mean_lower_bound(x, events, 0.95) == pytest.approx(
        expected, rel=1e-12
    )


def test_cluster_bootstrap_lower_bound_is_fifth_percentile() -> None:
    rng = np.random.default_rng(10)
    x = rng.normal(loc=0.2, size=90).tolist()
    events = [i // 3 for i in range(90)]
    lb = cluster_bootstrap_mean_lower_bound(x, events, n_resamples=3000, seed=4)
    two_sided = cluster_bootstrap_mean_ci(x, events, n_resamples=3000, seed=4)
    # The one-sided 95 percent bound (5th pct) is above the two-sided 2.5th pct.
    assert lb > two_sided.lo
    # Reproducible under a fixed seed.
    lb2 = cluster_bootstrap_mean_lower_bound(x, events, n_resamples=3000, seed=4)
    assert lb == lb2
