"""Brier score, the Murphy decomposition, and the ECE/MCE descriptive summaries.

Implements `docs/research/sources/calibration-and-validation-stats.md` sections
1.4 and 2.1-2.2. The Brier score and its Murphy (1973) three-term decomposition
(reliability, resolution, uncertainty) are the decomposition-based calibration
summaries; ECE and MCE are reported as DESCRIPTIVE summaries only (never the
headline verdict) because of their bin-count bias (Roelofs 2022, Kumar 2019).

The decomposition identity BS = REL - RES + UNC is exact when forecasts take a
finite set of distinct values (the bins ARE the values); for binned continuous
prices it carries a within-bin grouping term, so `murphy_decomposition` also
returns the residual so the report can state the discretization error rather
than hide it.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from .binning import BinScheme, assign_bins, bin_edges


def brier_score(p: Sequence[float], y: Sequence[int]) -> float:
    """Brier score: mean squared error of the probabilistic forecast.

      BS = (1/N) sum_i (p_i - y_i)^2

    Lower is better; range [0, 1] for binary outcomes.
    """
    pi = np.asarray(p, dtype=np.float64)
    yi = np.asarray(y, dtype=np.float64)
    if pi.shape != yi.shape:
        raise ValueError(f"p and y length mismatch: {pi.size} vs {yi.size}")
    if pi.size == 0:
        raise ValueError("p is empty")
    return float(np.mean((pi - yi) ** 2))


@dataclass(frozen=True)
class MurphyDecomposition:
    """The Murphy (1973) three-term Brier decomposition.

    `reliability` (calibration error, want small), `resolution`
    (discrimination, want large), `uncertainty` (irreducible base-rate
    variance). `brier` is the directly computed Brier score; `residual` is
    `brier - (reliability - resolution + uncertainty)`, the within-bin grouping
    term that is ~0 for discrete forecasts and small-but-nonzero for binned
    continuous prices.
    """

    reliability: float
    resolution: float
    uncertainty: float
    brier: float
    residual: float
    n_bins_effective: int


def murphy_decomposition(
    p: Sequence[float],
    y: Sequence[int],
    n_bins: int = 10,
    scheme: BinScheme = BinScheme.EQUAL_COUNT,
) -> MurphyDecomposition:
    """Murphy three-term decomposition of the Brier score.

    Groups predictions into `n_bins` bins (equal-count by default). Within bin
    k with n_k members, mean prediction p_k_bar and observed YES rate o_k_bar,
    overall base rate o_bar:

      REL = (1/N) sum_k n_k (p_k_bar - o_k_bar)^2
      RES = (1/N) sum_k n_k (o_k_bar - o_bar)^2
      UNC = o_bar (1 - o_bar)

    `n_bins_effective` is the number of non-empty bins actually used.
    """
    pi = np.asarray(p, dtype=np.float64)
    yi = np.asarray(y, dtype=np.float64)
    if pi.shape != yi.shape:
        raise ValueError(f"p and y length mismatch: {pi.size} vs {yi.size}")
    if pi.size == 0:
        raise ValueError("p is empty")
    n = int(pi.size)
    o_bar = float(yi.mean())
    uncertainty = o_bar * (1.0 - o_bar)

    edges = bin_edges(pi, n_bins, scheme)
    idx = assign_bins(pi, edges)
    rel = 0.0
    res = 0.0
    used = 0
    for b in range(len(edges) - 1):
        mask = idx == b
        n_k = int(mask.sum())
        if n_k == 0:
            continue
        used += 1
        p_k = float(pi[mask].mean())
        o_k = float(yi[mask].mean())
        rel += n_k * (p_k - o_k) ** 2
        res += n_k * (o_k - o_bar) ** 2
    rel /= n
    res /= n
    brier = float(np.mean((pi - yi) ** 2))
    residual = brier - (rel - res + uncertainty)
    return MurphyDecomposition(
        reliability=rel,
        resolution=res,
        uncertainty=uncertainty,
        brier=brier,
        residual=residual,
        n_bins_effective=used,
    )


@dataclass(frozen=True)
class CalibrationError:
    """Expected and maximum calibration error over a fixed binning."""

    ece: float
    mce: float
    n_bins_effective: int


def expected_calibration_error(
    p: Sequence[float],
    y: Sequence[int],
    n_bins: int = 10,
    scheme: BinScheme = BinScheme.EQUAL_WIDTH,
) -> CalibrationError:
    """ECE and MCE (descriptive only).

      ECE = sum_b (n_b / N) | acc_b - conf_b |
      MCE = max_b | acc_b - conf_b |

    where conf_b is the bin's mean prediction and acc_b its observed YES rate.
    Reported across several bin counts with the bin-count-bias caveat; the
    formal verdict rests on the Spiegelhalter test and the Wilson intervals,
    not on a single ECE value.
    """
    pi = np.asarray(p, dtype=np.float64)
    yi = np.asarray(y, dtype=np.float64)
    if pi.shape != yi.shape:
        raise ValueError(f"p and y length mismatch: {pi.size} vs {yi.size}")
    if pi.size == 0:
        raise ValueError("p is empty")
    n = int(pi.size)
    edges = bin_edges(pi, n_bins, scheme)
    idx = assign_bins(pi, edges)
    ece = 0.0
    mce = 0.0
    used = 0
    for b in range(len(edges) - 1):
        mask = idx == b
        n_b = int(mask.sum())
        if n_b == 0:
            continue
        used += 1
        conf_b = float(pi[mask].mean())
        acc_b = float(yi[mask].mean())
        gap = abs(acc_b - conf_b)
        ece += (n_b / n) * gap
        mce = max(mce, gap)
    return CalibrationError(ece=ece, mce=mce, n_bins_effective=used)
