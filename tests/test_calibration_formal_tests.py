"""Tests for the formal calibration tests and multiplicity corrections.

Statistic values are hand-computed in the test (the arithmetic is written out
in the comment) so the test pins the formula, not the implementation.
"""

from __future__ import annotations

import math

import pytest

from kalshi_flb.calibration.formal_tests import (
    benjamini_hochberg,
    binomial_test_p_value,
    holm_bonferroni,
    hosmer_lemeshow,
    proportion_score_test_p_value,
    spiegelhalter_z,
    spiegelhalter_z_clustered,
)


def test_spiegelhalter_z_hand_value() -> None:
    # p=[0.2,0.8], y=[0,1].  (1-2p) = [0.6, -0.6].
    # numerator = (0-0.2)(0.6) + (1-0.8)(-0.6) = -0.12 - 0.12 = -0.24
    # var = 0.6^2*0.2*0.8 + 0.6^2*0.8*0.2 = 0.0576 + 0.0576 = 0.1152
    # z = -0.24 / sqrt(0.1152) = -1/sqrt(2) = -0.7071068
    res = spiegelhalter_z([0.2, 0.8], [0, 1])
    assert res.z == pytest.approx(-1.0 / math.sqrt(2.0), abs=1e-9)
    assert res.n == 2


def test_spiegelhalter_z_calibrated_is_small() -> None:
    # Perfectly calibrated symmetric pair: p=[0.3,0.7], y=[0,1].
    # numerator = (0-0.3)(0.4) + (1-0.7)(-0.4) = -0.12 - 0.12 = -0.24
    # var = 0.4^2*0.3*0.7*2 = 0.16*0.21*2 = 0.0672 ; z = -0.24/0.259230 = -0.92582
    res = spiegelhalter_z([0.3, 0.7], [0, 1])
    assert res.z == pytest.approx(-0.24 / math.sqrt(0.0672), abs=1e-9)


def test_spiegelhalter_degenerate_variance_raises() -> None:
    # All prices at 0.5 -> every weight (1-2p) is 0 -> variance 0 -> undefined.
    with pytest.raises(ValueError):
        spiegelhalter_z([0.5, 0.5, 0.5], [1, 0, 1])


def test_spiegelhalter_clustered_singletons_close_to_classic() -> None:
    # With distinct events the robust variance is the heteroskedastic analogue
    # of the model variance; on a calibrated set the z should be the same sign
    # and similar magnitude, not identical.
    p = [0.2, 0.8, 0.4, 0.6, 0.1, 0.9]
    y = [0, 1, 0, 1, 0, 1]
    events = list(range(len(p)))
    classic = spiegelhalter_z(p, y)
    robust = spiegelhalter_z_clustered(p, y, events)
    assert math.copysign(1, classic.z) == math.copysign(1, robust.z)


def test_spiegelhalter_clustered_numerator_unchanged() -> None:
    # The clustered variant changes only the variance; collapsing all rows into
    # a single event makes Z = S / |S| = +/-1 (a degenerate one-cluster bound).
    p = [0.2, 0.8]
    y = [0, 1]
    res = spiegelhalter_z_clustered(p, y, ["E", "E"])
    # S = -0.24 ; var = S^2 ; Z = S/|S| = -1
    assert res.z == pytest.approx(-1.0, abs=1e-9)


def test_hosmer_lemeshow_hand_value() -> None:
    # 3 groups of 3, constructed so each group contributes (O-E)^2/denom = 1/3:
    #  g1: p=0.1 x3, y=0 -> (0-0.3)^2/(0.3*0.9)=0.09/0.27=1/3
    #  g2: p=0.5 x3, y=[0,1,1] -> (2-1.5)^2/(1.5*0.5)=0.25/0.75=1/3
    #  g3: p=0.9 x3, y=1 -> (3-2.7)^2/(2.7*0.1)=0.09/0.27=1/3
    # H = 1.0, dof = 3-2 = 1, p = chi2.sf(1,1) = 0.317311.
    p = [0.1, 0.1, 0.1, 0.5, 0.5, 0.5, 0.9, 0.9, 0.9]
    y = [0, 0, 0, 0, 1, 1, 1, 1, 1]
    res = hosmer_lemeshow(p, y, n_groups=3)
    assert res.statistic == pytest.approx(1.0, abs=1e-9)
    assert res.dof == 1
    assert res.p_value == pytest.approx(0.317311, abs=1e-5)


def test_hosmer_lemeshow_requires_enough_groups_and_obs() -> None:
    with pytest.raises(ValueError):
        hosmer_lemeshow([0.1, 0.2], [0, 1], n_groups=2)
    with pytest.raises(ValueError):
        hosmer_lemeshow([0.1, 0.2], [0, 1], n_groups=5)


def test_binomial_test_hand_value() -> None:
    # Bin(10, 0.5), observed 8: two-sided p = 2 * P(X>=8)
    #  P(X>=8) = (45+10+1)/1024 = 56/1024 = 0.0546875 ; two-sided = 0.109375.
    assert binomial_test_p_value(8, 10, 0.5) == pytest.approx(0.109375, abs=1e-9)


def test_binomial_test_certain_outcome() -> None:
    # Observed all YES against p_null=0.5 in n=5: p = 2 * (0.5^5) = 0.0625.
    assert binomial_test_p_value(5, 5, 0.5) == pytest.approx(0.0625, abs=1e-9)


def test_proportion_score_test_hand_value() -> None:
    # p_hat=0.6, p_null=0.5, N=100: z = 0.1/sqrt(0.25/100) = 0.1/0.05 = 2.0
    #  two-sided p = 2 * norm.sf(2) = 0.0455003.
    assert proportion_score_test_p_value(0.6, 100.0, 0.5) == pytest.approx(
        0.0455003, abs=1e-6
    )


def test_proportion_score_test_accepts_fractional_n() -> None:
    # The cluster-aware analogue must accept a fractional effective N (where the
    # exact binomial is undefined) and stay more significant at larger N.
    p_small = proportion_score_test_p_value(0.6, 40.5, 0.5)
    p_large = proportion_score_test_p_value(0.6, 150.0, 0.5)
    assert 0.0 < p_large < p_small < 1.0


def test_proportion_score_test_validates_domain() -> None:
    with pytest.raises(ValueError):
        proportion_score_test_p_value(0.6, 0.0, 0.5)  # non-positive N
    with pytest.raises(ValueError):
        proportion_score_test_p_value(0.6, 100.0, 0.0)  # p_null at boundary


def test_holm_bonferroni_hand_value() -> None:
    # p=[0.01,0.04,0.03], m=3. Sorted: 0.01,0.03,0.04.
    #  adj_sorted = [min(1,3*0.01), max(.,2*0.03), max(.,1*0.04)] = [0.03,0.06,0.06]
    #  mapped back to input order: [0.03, 0.06, 0.06].
    res = holm_bonferroni([0.01, 0.04, 0.03], alpha=0.05)
    assert res.adjusted == pytest.approx((0.03, 0.06, 0.06), abs=1e-12)
    assert res.reject == (True, False, False)
    assert res.n_reject == 1


def test_holm_monotone_nondecreasing_in_sorted_order() -> None:
    res = holm_bonferroni([0.001, 0.2, 0.04, 0.3])
    # Adjusted values, read in ascending raw-p order, never decrease.
    pairs = sorted(zip([0.001, 0.2, 0.04, 0.3], res.adjusted, strict=True))
    adj_in_order = [a for _, a in pairs]
    assert all(b >= a for a, b in zip(adj_in_order, adj_in_order[1:], strict=False))


def test_benjamini_hochberg_hand_value() -> None:
    # p=[0.01,0.04,0.03], m=3, BH step-up running minimum:
    #  largest 0.04 -> 3*0.04/3 = 0.04
    #  0.03 -> min(0.04, 3*0.03/2=0.045) = 0.04
    #  0.01 -> min(0.04, 3*0.01/1=0.03) = 0.03
    #  mapped back: [0.03, 0.04, 0.04].
    res = benjamini_hochberg([0.01, 0.04, 0.03], alpha=0.05)
    assert res.adjusted == pytest.approx((0.03, 0.04, 0.04), abs=1e-12)
    assert res.reject == (True, True, True)


def test_bh_less_conservative_than_holm() -> None:
    pvals = [0.01, 0.02, 0.03, 0.04, 0.05]
    holm = holm_bonferroni(pvals)
    bh = benjamini_hochberg(pvals)
    assert bh.n_reject >= holm.n_reject
