"""Confidence intervals for binomial proportions and for clustered means.

Implements the interval methods in
`docs/research/sources/calibration-and-validation-stats.md` section 3 and the
event-clustering reduction that METHODOLOGY section 4 requires.

Two families live here:

1. Per-bin proportion intervals on a reliability-diagram bin's observed YES
   frequency: Wilson score (primary) and Clopper-Pearson (the conservative
   cross-check for the most extreme longshot bins). Wald is deliberately NOT
   provided: it degenerates to zero width at k=0 or k=n, exactly the longshot
   regime, and the brief bans it.

2. Event-cluster-robust intervals. Mutually-exclusive sibling markets on one
   event are not independent draws (exactly one resolves YES), and markets on
   one election or release share a common resolution driver, so the naive
   binomial N overstates precision. The cluster-robust variance (a ratio /
   linearization estimator) and the resulting effective sample size feed both
   the clustered Wilson interval (for proportions) and the cluster-robust mean
   interval (for the net-of-cost edge that the kill gate scores). A
   nonparametric cluster bootstrap is offered as an assumption-light
   cross-check that captures the within-cluster correlation sign directly.

All public functions take plain Python sequences and return plain floats or
small frozen dataclasses; numpy is used internally only.
"""

from __future__ import annotations

import math
import random
from collections.abc import Hashable, Sequence
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt
from scipy import stats

# The 0.975 standard-normal quantile, i.e. z for a two-sided 95 percent
# interval. Computed once from scipy so the constant is not transcribed.
Z_95: float = float(stats.norm.ppf(0.975))


def z_for_confidence(confidence: float) -> float:
    """The two-sided z multiplier for a given confidence level (e.g. 0.95)."""
    if not (0.0 < confidence < 1.0):
        raise ValueError(f"confidence must be in (0, 1); got {confidence}")
    return float(stats.norm.ppf(1.0 - (1.0 - confidence) / 2.0))


def z_for_one_sided(confidence: float) -> float:
    """The ONE-sided z multiplier (e.g. 0.95 -> 1.645, not 1.96).

    The kill gate (PRE_REGISTRATION.md section 9 criterion 1) is a one-sided
    95 percent lower confidence bound, so the gate uses this multiplier, NOT the
    two-sided `Z_95`. Provided as a named helper so the one-sided convention is
    explicit at the call seam and cannot be confused with the two-sided z.
    """
    if not (0.0 < confidence < 1.0):
        raise ValueError(f"confidence must be in (0, 1); got {confidence}")
    return float(stats.norm.ppf(confidence))


def wilson_from_phat(p_hat: float, n: float, z: float = Z_95) -> tuple[float, float]:
    """Wilson score interval from an observed proportion and a sample size.

    `n` may be a fractional effective sample size (the clustering reduction),
    so it is typed as float. The interval never leaves [0, 1] and stays
    sensible at p_hat = 0 or 1, which is the whole reason Wald is banned here.

      center = (p_hat + z^2/2n) / (1 + z^2/n)
      half   = (z / (1 + z^2/n)) * sqrt( p_hat(1-p_hat)/n + z^2/4n^2 )

    Raises ValueError for n <= 0 or p_hat outside [0, 1].
    """
    if n <= 0.0:
        raise ValueError(f"n must be positive; got {n}")
    if not (0.0 <= p_hat <= 1.0):
        raise ValueError(f"p_hat must be in [0, 1]; got {p_hat}")
    z2 = z * z
    denom = 1.0 + z2 / n
    center = (p_hat + z2 / (2.0 * n)) / denom
    half = (z / denom) * math.sqrt(p_hat * (1.0 - p_hat) / n + z2 / (4.0 * n * n))
    lo = max(0.0, center - half)
    hi = min(1.0, center + half)
    return lo, hi


def wilson_interval(successes: int, n: int, z: float = Z_95) -> tuple[float, float]:
    """Wilson score interval for `successes` YES out of `n` contracts."""
    if n <= 0:
        raise ValueError(f"n must be positive; got {n}")
    if not (0 <= successes <= n):
        raise ValueError(f"successes must be in [0, n]; got {successes} of {n}")
    return wilson_from_phat(successes / n, float(n), z)


def clopper_pearson(
    successes: int, n: int, confidence: float = 0.95
) -> tuple[float, float]:
    """Clopper-Pearson exact interval via the Beta-quantile inversion.

    Guarantees at least nominal coverage (conservative). Reported alongside
    Wilson for the most extreme longshot bins as a coverage guarantee. At
    k=0 the lower bound is 0; at k=n the upper bound is 1.
    """
    if n <= 0:
        raise ValueError(f"n must be positive; got {n}")
    if not (0 <= successes <= n):
        raise ValueError(f"successes must be in [0, n]; got {successes} of {n}")
    alpha = 1.0 - confidence
    if successes == 0:
        lo = 0.0
    else:
        lo = float(stats.beta.ppf(alpha / 2.0, successes, n - successes + 1))
    if successes == n:
        hi = 1.0
    else:
        hi = float(stats.beta.ppf(1.0 - alpha / 2.0, successes + 1, n - successes))
    return lo, hi


@dataclass(frozen=True)
class ClusterProportion:
    """A proportion estimate with its event-cluster-robust precision.

    `effective_n` is `p_hat(1 - p_hat) / var_robust`, the binomial-equivalent
    sample size implied by the cluster-robust variance. It is NOT clamped to
    `n_obs`: mutually-exclusive sibling markets are NEGATIVELY correlated
    within an event (exactly one resolves YES), which genuinely reduces the
    variance and can push `effective_n` above `n_obs`. `inflated` flags that
    case so the report does not silently claim more precision than `n_obs`
    draws when reading a single bin; the design effect `n_obs / effective_n`
    is reported either way.
    """

    p_hat: float
    var_robust: float
    n_obs: int
    n_clusters: int
    effective_n: float
    inflated: bool


def cluster_robust_proportion(
    y: Sequence[int], event_id: Sequence[Hashable]
) -> ClusterProportion:
    """Observed YES proportion with a cluster-robust (linearization) variance.

    The proportion is the ratio estimator p_hat = sum(y) / n. Its variance is
    the standard ratio / linearization estimator that treats each event as the
    sampling unit:

      var = (C / (C - 1)) * sum_c (s_c - p_hat * n_c)^2 / (sum_c n_c)^2

    where event c has n_c contracts and s_c YES. With singleton clusters this
    reduces (up to the C/(C-1) finite-population factor) to the empirical
    binomial variance, the natural sanity check. Requires at least two
    clusters; with one cluster the between-cluster variance is unidentified.
    """
    if len(y) != len(event_id):
        raise ValueError(f"y and event_id length mismatch: {len(y)} vs {len(event_id)}")
    if len(y) == 0:
        raise ValueError("y is empty")
    yi = np.asarray(y, dtype=np.float64)
    n_obs = int(yi.size)
    total = float(yi.sum())
    p_hat = total / n_obs

    sums: dict[Hashable, float] = {}
    sizes: dict[Hashable, int] = {}
    for label, yv in zip(event_id, yi, strict=True):
        sums[label] = sums.get(label, 0.0) + float(yv)
        sizes[label] = sizes.get(label, 0) + 1
    c = len(sums)
    if c < 2:
        raise ValueError(
            "cluster-robust variance needs >= 2 event clusters; "
            f"got {c} (the between-cluster variance is unidentified)"
        )

    ss = 0.0
    for label in sums:
        ss += (sums[label] - p_hat * sizes[label]) ** 2
    denom = float(n_obs) ** 2
    var_robust = (c / (c - 1.0)) * ss / denom

    if var_robust <= 0.0 or p_hat <= 0.0 or p_hat >= 1.0:
        # Degenerate (all-YES, all-NO, or zero between-cluster spread): the
        # binomial-equivalent N is not meaningful; fall back to the observed N
        # and let the proportion interval handle the boundary.
        effective_n = float(n_obs)
        inflated = False
    else:
        effective_n = p_hat * (1.0 - p_hat) / var_robust
        inflated = effective_n > n_obs
    return ClusterProportion(
        p_hat=p_hat,
        var_robust=var_robust,
        n_obs=n_obs,
        n_clusters=c,
        effective_n=effective_n,
        inflated=inflated,
    )


def wilson_interval_clustered(
    y: Sequence[int], event_id: Sequence[Hashable], z: float = Z_95
) -> tuple[float, float]:
    """Wilson interval on the clustering-reduced effective sample size."""
    cp = cluster_robust_proportion(y, event_id)
    return wilson_from_phat(cp.p_hat, cp.effective_n, z)


def wilson_lower_bound(
    successes: int, n: int, one_sided_confidence: float = 0.95
) -> float:
    """One-sided Wilson lower confidence bound on a YES proportion.

    The kill-gate criterion-1 quantity: the lower endpoint of the Wilson
    interval computed with the ONE-sided z (1.645 at 95 percent, not 1.96).
    """
    if n <= 0:
        raise ValueError(f"n must be positive; got {n}")
    if not (0 <= successes <= n):
        raise ValueError(f"successes must be in [0, n]; got {successes} of {n}")
    z = z_for_one_sided(one_sided_confidence)
    lo, _ = wilson_from_phat(successes / n, float(n), z)
    return lo


def wilson_lower_bound_clustered(
    y: Sequence[int],
    event_id: Sequence[Hashable],
    one_sided_confidence: float = 0.95,
) -> float:
    """Event-clustered one-sided Wilson lower bound (the gate proportion)."""
    z = z_for_one_sided(one_sided_confidence)
    cp = cluster_robust_proportion(y, event_id)
    lo, _ = wilson_from_phat(cp.p_hat, cp.effective_n, z)
    return lo


@dataclass(frozen=True)
class MeanInterval:
    """A mean estimate with a symmetric normal-approximation interval."""

    mean: float
    se: float
    lo: float
    hi: float
    n_obs: int
    n_clusters: int


def cluster_robust_mean_ci(
    values: Sequence[float], event_id: Sequence[Hashable], z: float = Z_95
) -> MeanInterval:
    """Cluster-robust CI for a mean (the net-of-cost edge the gate scores).

    The edge is an average over contracts, not a proportion, so the kill-gate
    lower bound on it uses a cluster-robust standard error: cluster the values
    by event, form per-cluster sums, and use the between-cluster spread of the
    cluster means of the centered values. This is the mean analogue of
    `cluster_robust_proportion` and reduces to the ordinary SE/sqrt(n) form
    when every cluster is a singleton.
    """
    if len(values) != len(event_id):
        raise ValueError(
            f"values and event_id length mismatch: {len(values)} vs {len(event_id)}"
        )
    if len(values) == 0:
        raise ValueError("values is empty")
    xi = np.asarray(values, dtype=np.float64)
    n_obs = int(xi.size)
    mean = float(xi.mean())

    sums: dict[Hashable, float] = {}
    sizes: dict[Hashable, int] = {}
    for label, xv in zip(event_id, xi, strict=True):
        sums[label] = sums.get(label, 0.0) + float(xv)
        sizes[label] = sizes.get(label, 0) + 1
    c = len(sums)
    if c < 2:
        raise ValueError(
            f"cluster-robust mean CI needs >= 2 event clusters; got {c}"
        )
    # Var(sum_i (x_i - mean)) estimated by the between-cluster sum of squares
    # of the centered cluster totals; divide by n^2 for the mean.
    ss = 0.0
    for label in sums:
        ss += (sums[label] - mean * sizes[label]) ** 2
    var_mean = (c / (c - 1.0)) * ss / (float(n_obs) ** 2)
    se = math.sqrt(var_mean)
    return MeanInterval(
        mean=mean,
        se=se,
        lo=mean - z * se,
        hi=mean + z * se,
        n_obs=n_obs,
        n_clusters=c,
    )


def cluster_robust_mean_lower_bound(
    values: Sequence[float],
    event_id: Sequence[Hashable],
    one_sided_confidence: float = 0.95,
) -> float:
    """One-sided cluster-robust lower bound on a mean (the gate edge).

    Kill-gate criterion 1 on the net-of-cost edge: mean minus the ONE-sided z
    (1.645 at 95 percent) times the cluster-robust standard error.
    """
    z = z_for_one_sided(one_sided_confidence)
    return cluster_robust_mean_ci(values, event_id, z).lo


def _cluster_bootstrap_means(
    values: Sequence[float],
    event_id: Sequence[Hashable],
    n_resamples: int,
    seed: int,
) -> tuple[npt.NDArray[np.float64], int]:
    """Resample whole event clusters with replacement; return the (means, C).

    The cluster is the exchangeable unit, so each resample draws C clusters with
    replacement and recomputes the contract-weighted mean. Shared by the
    two-sided CI and the one-sided lower bound so they use one resampling path.
    """
    if len(values) != len(event_id):
        raise ValueError(
            f"values and event_id length mismatch: {len(values)} vs {len(event_id)}"
        )
    if len(values) == 0:
        raise ValueError("values is empty")
    if n_resamples < 1:
        raise ValueError(f"n_resamples must be >= 1; got {n_resamples}")
    groups: dict[Hashable, list[float]] = {}
    for label, xv in zip(event_id, values, strict=True):
        groups.setdefault(label, []).append(float(xv))
    labels = list(groups.keys())
    c = len(labels)
    if c < 2:
        raise ValueError(f"cluster bootstrap needs >= 2 event clusters; got {c}")
    cluster_sums = [math.fsum(groups[label]) for label in labels]
    cluster_sizes = [len(groups[label]) for label in labels]

    rng = random.Random(seed)
    means: list[float] = []
    for _ in range(n_resamples):
        tot = 0.0
        cnt = 0
        for _ in range(c):
            j = rng.randrange(c)
            tot += cluster_sums[j]
            cnt += cluster_sizes[j]
        means.append(tot / cnt)
    return np.asarray(means, dtype=np.float64), c


def cluster_bootstrap_mean_ci(
    values: Sequence[float],
    event_id: Sequence[Hashable],
    *,
    n_resamples: int = 10000,
    confidence: float = 0.95,
    seed: int = 0,
) -> MeanInterval:
    """Nonparametric cluster bootstrap two-sided CI for a mean.

    Assumption-light: it captures the within-cluster correlation sign without
    the linearization's normal approximation. The cross-check on
    `cluster_robust_mean_ci` for the kill gate.
    """
    arr, c = _cluster_bootstrap_means(values, event_id, n_resamples, seed)
    alpha = 1.0 - confidence
    return MeanInterval(
        mean=float(np.mean(np.asarray(values, dtype=np.float64))),
        se=float(arr.std(ddof=1)),
        lo=float(np.quantile(arr, alpha / 2.0)),
        hi=float(np.quantile(arr, 1.0 - alpha / 2.0)),
        n_obs=len(values),
        n_clusters=c,
    )


def cluster_bootstrap_mean_lower_bound(
    values: Sequence[float],
    event_id: Sequence[Hashable],
    *,
    one_sided_confidence: float = 0.95,
    n_resamples: int = 10000,
    seed: int = 0,
) -> float:
    """One-sided cluster bootstrap lower bound: the (1 - confidence) percentile.

    The bootstrap cross-check on `cluster_robust_mean_lower_bound` for the kill
    gate. For a one-sided 95 percent bound this is the 5th percentile of the
    cluster-resampled means, NOT the two-sided 2.5th percentile.
    """
    if not (0.0 < one_sided_confidence < 1.0):
        raise ValueError(
            f"one_sided_confidence must be in (0, 1); got {one_sided_confidence}"
        )
    arr, _ = _cluster_bootstrap_means(values, event_id, n_resamples, seed)
    return float(np.quantile(arr, 1.0 - one_sided_confidence))
