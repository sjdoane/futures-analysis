"""The assembled reliability diagram: binning + clustered intervals + tests.

Composes `binning`, `intervals`, and `formal_tests` into the single object that
METHODOLOGY section 4 calls for: per-bin observed YES frequency with
event-clustered Wilson error bars and an exact binomial test, the across-bin
Holm correction, and the cluster-robust Spiegelhalter z as the global headline.

This module owns no new statistics; it wires the tested primitives together and
records the clustering fallbacks honestly (a bin with fewer than two event
clusters cannot support the cluster-robust variance, so it falls back to the
unclustered Wilson interval and is flagged).
"""

from __future__ import annotations

from collections.abc import Hashable, Sequence
from dataclasses import dataclass

import numpy as np

from .binning import MIN_YES_PER_BIN, BinScheme, assign_bins, bin_edges
from .formal_tests import (
    MultiplicityResult,
    SpiegelhalterResult,
    binomial_test_p_value,
    holm_bonferroni,
    proportion_score_test_p_value,
    spiegelhalter_z_clustered,
)
from .intervals import (
    Z_95,
    cluster_robust_proportion,
    wilson_from_phat,
    wilson_interval,
    z_for_confidence,
)


@dataclass(frozen=True)
class ReliabilityBin:
    """One reliability-diagram bin with its interval, test, and clustering audit."""

    index: int
    lo_edge: float
    hi_edge: float
    n: int
    n_yes: int
    mean_p: float
    observed_freq: float
    wilson_lo: float
    wilson_hi: float
    effective_n: float
    design_effect: float
    binomial_p: float
    clustered: bool
    underpowered: bool


@dataclass(frozen=True)
class ReliabilityDiagram:
    """A full reliability diagram over one (scheme, bin-count) choice."""

    scheme: BinScheme
    n_bins_requested: int
    n_bins_effective: int
    confidence: float
    n_obs: int
    n_clusters: int
    base_rate: float
    bins: tuple[ReliabilityBin, ...]
    holm: MultiplicityResult
    spiegelhalter: SpiegelhalterResult


def _as_labels(
    event_id: Sequence[Hashable] | None, n: int
) -> list[Hashable]:
    if event_id is None:
        return list(range(n))
    if len(event_id) != n:
        raise ValueError(f"event_id length {len(event_id)} != n {n}")
    return list(event_id)


def compute_reliability(
    p: Sequence[float],
    y: Sequence[int],
    event_id: Sequence[Hashable] | None = None,
    *,
    n_bins: int = 10,
    scheme: BinScheme = BinScheme.EQUAL_COUNT,
    confidence: float = 0.95,
    min_yes_per_bin: int = MIN_YES_PER_BIN,
    holm_alpha: float = 0.05,
) -> ReliabilityDiagram:
    """Assemble a reliability diagram with clustered intervals and tests.

    `event_id` clusters the Wilson intervals, the binomial localization, and the
    Spiegelhalter test at the event level; passing None treats every contract as
    its own cluster (the independent-draw assumption, used only when no event
    grouping is available). Each bin gets a cluster-robust Wilson interval (or
    the unclustered interval when the bin holds fewer than two events) and an
    exact two-sided binomial test of its observed YES count against its mean
    price; the binomial p-values are Holm-corrected across the bins.
    """
    pi = np.asarray(p, dtype=np.float64)
    yi = np.asarray(y, dtype=np.float64)
    if pi.shape != yi.shape:
        raise ValueError(f"p and y length mismatch: {pi.size} vs {yi.size}")
    if pi.size == 0:
        raise ValueError("p is empty")
    n = int(pi.size)
    labels = _as_labels(event_id, n)
    z = z_for_confidence(confidence) if confidence != 0.95 else Z_95

    edges = bin_edges(pi, n_bins, scheme)
    idx = assign_bins(pi, edges)

    raw_bins: list[ReliabilityBin] = []
    binom_p: list[float] = []
    for b in range(edges.size - 1):
        mask = idx == b
        nb = int(mask.sum())
        if nb == 0:
            continue
        yb = yi[mask].astype(int)
        n_yes = int(yb.sum())
        n_no = nb - n_yes
        mean_p = float(pi[mask].mean())
        observed = n_yes / nb
        bin_labels = [labels[i] for i in np.nonzero(mask)[0].tolist()]

        clustered = False
        try:
            cp = cluster_robust_proportion(yb.tolist(), bin_labels)
            # The degenerate (all-YES/all-NO or zero between-cluster spread)
            # fallback returns effective_n = n_obs with var_robust == 0; that is
            # NOT a cluster-robust treatment, so it is reported as unclustered.
            if cp.var_robust > 0.0:
                eff_n = cp.effective_n
                clustered = True
            else:
                eff_n = float(nb)
            lo, hi = wilson_from_phat(observed, eff_n, z)
        except ValueError:
            # Fewer than two events in the bin: unclustered Wilson interval.
            eff_n = float(nb)
            lo, hi = wilson_interval(n_yes, nb, z)
        design_effect = nb / eff_n if eff_n > 0 else float("inf")

        # Per-bin localizer: a cluster-aware score test on the effective N when
        # the bin is cluster-reduced (so the binomial p matches the clustered
        # Wilson bars), else the exact binomial on the integer count. Guard the
        # score test's open-interval p_null domain (mean_p can hit 0/1 at the
        # extreme bins) by falling back to the exact binomial there.
        if clustered and 0.0 < mean_p < 1.0:
            bp = proportion_score_test_p_value(observed, eff_n, mean_p)
        else:
            bp = binomial_test_p_value(n_yes, nb, mean_p)
        binom_p.append(bp)
        raw_bins.append(
            ReliabilityBin(
                index=b,
                lo_edge=float(edges[b]),
                hi_edge=float(edges[b + 1]),
                n=nb,
                n_yes=n_yes,
                mean_p=mean_p,
                observed_freq=observed,
                wilson_lo=lo,
                wilson_hi=hi,
                effective_n=eff_n,
                design_effect=design_effect,
                binomial_p=bp,
                clustered=clustered,
                underpowered=(n_yes < min_yes_per_bin or n_no < min_yes_per_bin),
            )
        )

    holm = holm_bonferroni(binom_p, holm_alpha)
    n_clusters = len(set(labels))
    spiegel = spiegelhalter_z_clustered(pi.tolist(), yi.astype(int).tolist(), labels)

    return ReliabilityDiagram(
        scheme=scheme,
        n_bins_requested=n_bins,
        n_bins_effective=len(raw_bins),
        confidence=confidence,
        n_obs=n,
        n_clusters=n_clusters,
        base_rate=float(yi.mean()),
        bins=tuple(raw_bins),
        holm=holm,
        spiegelhalter=spiegel,
    )
