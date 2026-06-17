"""Formal calibration tests and multiplicity corrections.

Implements `docs/research/sources/calibration-and-validation-stats.md` sections
2.3, 2.4, 2.5 and the across-bin multiplicity control in section 6, as required
by METHODOLOGY section 4:

- Spiegelhalter (1986) z-test: the PRIMARY global calibration test. No binning,
  so it sidesteps the bin-count critique. A cluster-robust variant uses the
  event-cluster sandwich variance for the same statistic.
- Hosmer-Lemeshow: a SUBORDINATE, bin-count-dependent cross-check.
- Per-bin exact binomial tests: localize the FLB band.
- Holm-Bonferroni (primary) and Benjamini-Hochberg: across-bin multiplicity
  control so a sweep of bins does not manufacture spurious mispriced bands.

The statistic formulas are tested against hand-computed values in
tests/test_calibration_formal_tests.py.
"""

from __future__ import annotations

import math
from collections.abc import Hashable, Sequence
from dataclasses import dataclass

import numpy as np
from scipy import stats


@dataclass(frozen=True)
class SpiegelhalterResult:
    """The Spiegelhalter z statistic and its two-sided normal p-value."""

    z: float
    p_value: float
    n: int


def spiegelhalter_z(p: Sequence[float], y: Sequence[int]) -> SpiegelhalterResult:
    """Spiegelhalter (1986) calibration z-test.

      Z = sum_i (y_i - p_i)(1 - 2 p_i)
          / sqrt( sum_i (1 - 2 p_i)^2 p_i (1 - p_i) )

    Under the null that the forecasts are calibrated, E[y_i] = p_i, so the
    numerator has mean zero and Z is approximately standard normal; |Z| > 1.96
    rejects calibration at 5 percent. A positive Z means realized YES rates run
    BELOW price on average at the favorite end and ABOVE at the longshot end is
    encoded in the sign through the (1 - 2p) weights; the report reads the sign
    against the reliability diagram rather than from Z alone.
    """
    pi = np.asarray(p, dtype=np.float64)
    yi = np.asarray(y, dtype=np.float64)
    if pi.shape != yi.shape:
        raise ValueError(f"p and y length mismatch: {pi.size} vs {yi.size}")
    if pi.size == 0:
        raise ValueError("p is empty")
    if np.any(pi < 0.0) or np.any(pi > 1.0):
        raise ValueError("p has entries outside [0, 1]")
    w = 1.0 - 2.0 * pi
    numerator = float(np.sum((yi - pi) * w))
    var = float(np.sum(w * w * pi * (1.0 - pi)))
    if var <= 0.0:
        raise ValueError(
            "Spiegelhalter variance is non-positive (all prices at 0/0.5/1); "
            "the test is undefined for this degenerate price set"
        )
    z = numerator / np.sqrt(var)
    p_value = float(2.0 * stats.norm.sf(abs(z)))
    return SpiegelhalterResult(z=float(z), p_value=p_value, n=int(pi.size))


def spiegelhalter_z_clustered(
    p: Sequence[float], y: Sequence[int], event_id: Sequence[Hashable]
) -> SpiegelhalterResult:
    """Event-cluster-robust Spiegelhalter z.

    The numerator S = sum_i (y_i - p_i)(1 - 2 p_i) is unchanged. The variance
    is estimated by the event-cluster sandwich: the sum over events of the
    squared per-event contribution u_c = sum_{i in c} (y_i - p_i)(1 - 2 p_i).
    Each contribution has mean zero under the null, so sum_c u_c^2 consistently
    estimates Var(S) when events are independent, while absorbing the
    within-event dependence the model variance ignores. Reported on the
    clustering-reduced precision per METHODOLOGY section 4.
    """
    pi = np.asarray(p, dtype=np.float64)
    yi = np.asarray(y, dtype=np.float64)
    if pi.shape != yi.shape or pi.size != len(event_id):
        raise ValueError("p, y, event_id length mismatch")
    if pi.size == 0:
        raise ValueError("p is empty")
    if np.any(pi < 0.0) or np.any(pi > 1.0):
        raise ValueError("p has entries outside [0, 1]")
    contrib = (yi - pi) * (1.0 - 2.0 * pi)
    sums: dict[Hashable, float] = {}
    for label, cv in zip(event_id, contrib, strict=True):
        sums[label] = sums.get(label, 0.0) + float(cv)
    numerator = float(sum(sums.values()))
    var = float(sum(v * v for v in sums.values()))
    if var <= 0.0:
        raise ValueError("cluster-robust Spiegelhalter variance is non-positive")
    z = numerator / np.sqrt(var)
    p_value = float(2.0 * stats.norm.sf(abs(z)))
    return SpiegelhalterResult(z=float(z), p_value=p_value, n=int(pi.size))


@dataclass(frozen=True)
class HosmerLemeshowResult:
    """The Hosmer-Lemeshow chi-square statistic, its dof, and p-value."""

    statistic: float
    dof: int
    p_value: float
    n_groups: int


def hosmer_lemeshow(
    p: Sequence[float], y: Sequence[int], n_groups: int = 10
) -> HosmerLemeshowResult:
    """Hosmer-Lemeshow goodness-of-fit test (subordinate cross-check).

    Groups by equal-count quantiles of predicted probability into `n_groups`
    bins; with O_g observed YES, E_g = sum of p in group, n_g per group:

      H = sum_g (O_g - E_g)^2 / ( E_g (1 - E_g / n_g) )

    compared to chi-square with `n_groups - 2` degrees of freedom. Explicitly
    subordinate to the Spiegelhalter z-test because H depends on the arbitrary
    group count and rejects practically irrelevant miscalibration in large
    samples (Paul-Pennell-Lemeshow 2013).
    """
    pi = np.asarray(p, dtype=np.float64)
    yi = np.asarray(y, dtype=np.float64)
    if pi.shape != yi.shape:
        raise ValueError(f"p and y length mismatch: {pi.size} vs {yi.size}")
    if n_groups < 3:
        raise ValueError(f"n_groups must be >= 3 (dof = G - 2 > 0); got {n_groups}")
    if pi.size < n_groups:
        raise ValueError(f"need at least n_groups={n_groups} observations; got {pi.size}")

    order = np.argsort(pi, kind="stable")
    p_sorted = pi[order]
    y_sorted = yi[order]
    # Equal-count groups: split the sorted index range into n_groups near-equal
    # contiguous chunks (np.array_split handles a non-divisible length).
    chunks_p = np.array_split(p_sorted, n_groups)
    chunks_y = np.array_split(y_sorted, n_groups)

    h = 0.0
    for cp, cy in zip(chunks_p, chunks_y, strict=True):
        ng = int(cp.size)
        if ng == 0:
            continue
        e_g = float(cp.sum())
        o_g = float(cy.sum())
        denom = e_g * (1.0 - e_g / ng)
        if denom <= 0.0:
            # A group with all p≈0 or all p≈1 contributes no usable term; skip
            # it rather than divide by zero (the dof note in the report covers
            # this rare degenerate-group case).
            continue
        h += (o_g - e_g) ** 2 / denom

    dof = n_groups - 2
    p_value = float(stats.chi2.sf(h, dof))
    return HosmerLemeshowResult(
        statistic=h, dof=dof, p_value=p_value, n_groups=n_groups
    )


def binomial_test_p_value(successes: int, n: int, p_null: float) -> float:
    """Two-sided exact binomial p-value for the null YES rate = `p_null`.

    Tests whether a calibration bin's observed YES count is consistent with
    its mean price. Localizes the FLB band when read across bins (with a
    multiplicity correction).
    """
    if n <= 0:
        raise ValueError(f"n must be positive; got {n}")
    if not (0 <= successes <= n):
        raise ValueError(f"successes must be in [0, n]; got {successes} of {n}")
    if not (0.0 <= p_null <= 1.0):
        raise ValueError(f"p_null must be in [0, 1]; got {p_null}")
    return float(stats.binomtest(successes, n, p_null, alternative="two-sided").pvalue)


def proportion_score_test_p_value(
    p_hat: float, effective_n: float, p_null: float
) -> float:
    """Two-sided score-test p-value for a proportion at a (fractional) N.

    z = (p_hat - p_null) / sqrt( p_null (1 - p_null) / effective_n ), compared
    to the standard normal. This is the cluster-aware analogue of the exact
    binomial test: the exact binomial is undefined at the fractional effective
    sample size that event clustering produces, so the per-bin localizer uses
    this on the bin's `effective_n` (matching the clustered Wilson error bars),
    falling back to the exact binomial only on an unclustered integer count.
    """
    if effective_n <= 0.0:
        raise ValueError(f"effective_n must be positive; got {effective_n}")
    if not (0.0 <= p_hat <= 1.0):
        raise ValueError(f"p_hat must be in [0, 1]; got {p_hat}")
    if not (0.0 < p_null < 1.0):
        raise ValueError(f"p_null must be in (0, 1); got {p_null}")
    se = math.sqrt(p_null * (1.0 - p_null) / effective_n)
    z = (p_hat - p_null) / se
    return float(2.0 * stats.norm.sf(abs(z)))


@dataclass(frozen=True)
class MultiplicityResult:
    """Outcome of a step-down/step-up multiple-testing correction.

    `reject[i]` and `adjusted[i]` align positionally with the input p-values,
    NOT with the internal sorted order, so a caller can map them straight back
    to bins.
    """

    reject: tuple[bool, ...]
    adjusted: tuple[float, ...]
    alpha: float
    n_reject: int


def holm_bonferroni(
    p_values: Sequence[float], alpha: float = 0.05
) -> MultiplicityResult:
    """Holm-Bonferroni step-down FWER control (the primary across-bin control).

    Sort p-values ascending; reject the k-th smallest while it is below
    alpha / (m - k) and all earlier ones were rejected (step-down). The
    adjusted p-value for the k-th smallest is the running maximum of
    (m - k) * p_(k), clipped to 1, in sorted order, then mapped back to input
    order.
    """
    pv = np.asarray(p_values, dtype=np.float64)
    if pv.size == 0:
        raise ValueError("p_values is empty")
    if np.any(pv < 0.0) or np.any(pv > 1.0):
        raise ValueError("p_values has entries outside [0, 1]")
    if not (0.0 < alpha < 1.0):
        raise ValueError(f"alpha must be in (0, 1); got {alpha}")
    m = int(pv.size)
    order = np.argsort(pv, kind="stable")
    adjusted_sorted = np.empty(m, dtype=np.float64)
    running = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, (m - rank) * float(pv[idx]))
        running = max(running, val)
        adjusted_sorted[rank] = running
    adjusted = np.empty(m, dtype=np.float64)
    adjusted[order] = adjusted_sorted
    reject = adjusted <= alpha
    return MultiplicityResult(
        reject=tuple(bool(r) for r in reject),
        adjusted=tuple(float(a) for a in adjusted),
        alpha=alpha,
        n_reject=int(reject.sum()),
    )


def benjamini_hochberg(
    p_values: Sequence[float], alpha: float = 0.05
) -> MultiplicityResult:
    """Benjamini-Hochberg step-up FDR control (the cross-check on Holm).

    Reports BH-adjusted p-values (the step-up running minimum of m * p_(k) / k)
    mapped back to input order; less conservative than Holm, controlling the
    false discovery rate rather than the familywise error rate.
    """
    pv = np.asarray(p_values, dtype=np.float64)
    if pv.size == 0:
        raise ValueError("p_values is empty")
    if np.any(pv < 0.0) or np.any(pv > 1.0):
        raise ValueError("p_values has entries outside [0, 1]")
    if not (0.0 < alpha < 1.0):
        raise ValueError(f"alpha must be in (0, 1); got {alpha}")
    m = int(pv.size)
    order = np.argsort(pv, kind="stable")
    adjusted_sorted = np.empty(m, dtype=np.float64)
    running = 1.0
    # Step-up: iterate from the largest p-value down, keeping a running minimum.
    for rank in range(m - 1, -1, -1):
        idx = order[rank]
        val = min(1.0, m * float(pv[idx]) / (rank + 1))
        running = min(running, val)
        adjusted_sorted[rank] = running
    adjusted = np.empty(m, dtype=np.float64)
    adjusted[order] = adjusted_sorted
    reject = adjusted <= alpha
    return MultiplicityResult(
        reject=tuple(bool(r) for r in reject),
        adjusted=tuple(float(a) for a in adjusted),
        alpha=alpha,
        n_reject=int(reject.sum()),
    )
