"""Calibration measurement for the Kalshi FLB study (Phase 2).

The statistical core that turns a panel of (price, realized outcome) pairs into
the reliability diagram, the formal calibration verdict, and the inputs to the
kill gate. Every helper is a transcription of a cited method (see
`docs/research/sources/calibration-and-validation-stats.md`) tested against a
hand-computed or literature value.

Public surface, grouped by source-note section:
- binning (1.2): equal-count / equal-width bin edges, assignment, per-bin counts.
- intervals (3): Wilson, Clopper-Pearson, event-cluster-robust proportion and
  mean intervals, and the cluster bootstrap.
- formal_tests (2.3-2.5, 6): Spiegelhalter z (primary), Hosmer-Lemeshow,
  per-bin binomial, Holm / Benjamini-Hochberg corrections.
- scores (1.4, 2.1-2.2): Brier, Murphy decomposition, ECE / MCE.
- maps (1.3): isotonic regression and lowess.
- reliability: the assembled diagram.
- analytics_reuse (5): the engine's PSR / DSR / bootstrap, re-exported.
"""

from __future__ import annotations

from .binning import (
    MIN_YES_PER_BIN,
    BinScheme,
    BinSummary,
    assign_bins,
    bin_edges,
    summarize_bins,
)
from .formal_tests import (
    HosmerLemeshowResult,
    MultiplicityResult,
    SpiegelhalterResult,
    benjamini_hochberg,
    binomial_test_p_value,
    holm_bonferroni,
    hosmer_lemeshow,
    proportion_score_test_p_value,
    spiegelhalter_z,
    spiegelhalter_z_clustered,
)
from .intervals import (
    Z_95,
    ClusterProportion,
    MeanInterval,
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
from .maps import IsotonicCalibrationMap, isotonic_calibration, lowess
from .reliability import (
    ReliabilityBin,
    ReliabilityDiagram,
    compute_reliability,
)
from .scores import (
    CalibrationError,
    MurphyDecomposition,
    brier_score,
    expected_calibration_error,
    murphy_decomposition,
)

__all__ = [
    "MIN_YES_PER_BIN",
    "Z_95",
    "BinScheme",
    "BinSummary",
    "CalibrationError",
    "ClusterProportion",
    "HosmerLemeshowResult",
    "IsotonicCalibrationMap",
    "MeanInterval",
    "MultiplicityResult",
    "MurphyDecomposition",
    "ReliabilityBin",
    "ReliabilityDiagram",
    "SpiegelhalterResult",
    "assign_bins",
    "benjamini_hochberg",
    "bin_edges",
    "binomial_test_p_value",
    "brier_score",
    "clopper_pearson",
    "cluster_bootstrap_mean_ci",
    "cluster_bootstrap_mean_lower_bound",
    "cluster_robust_mean_ci",
    "cluster_robust_mean_lower_bound",
    "cluster_robust_proportion",
    "compute_reliability",
    "expected_calibration_error",
    "holm_bonferroni",
    "hosmer_lemeshow",
    "isotonic_calibration",
    "lowess",
    "murphy_decomposition",
    "proportion_score_test_p_value",
    "spiegelhalter_z",
    "spiegelhalter_z_clustered",
    "summarize_bins",
    "wilson_from_phat",
    "wilson_interval",
    "wilson_interval_clustered",
    "wilson_lower_bound",
    "wilson_lower_bound_clustered",
    "z_for_confidence",
    "z_for_one_sided",
]
