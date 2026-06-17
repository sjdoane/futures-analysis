"""Reliability-diagram binning: equal-count (primary) and equal-width (cross-check).

Implements `docs/research/sources/calibration-and-validation-stats.md` section
1.2 and the per-bin minimum-count rule in PRE_REGISTRATION.md section 7. The
Kalshi price distribution is bimodal (most mass below 0.10 or above 0.90), so
equal-count bins are the primary scheme: they keep enough realized YES counts in
the longshot and favorite bins where the FLB lives, where equal-width bins would
be near-empty and high-variance.

Equal-count edges are data-dependent quantiles; with heavy ties at round prices
the distinct-quantile count can fall below the requested bin count, so the edges
are de-duplicated and the EFFECTIVE bin count is reported rather than forced.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum

import numpy as np
import numpy.typing as npt

# PRE_REGISTRATION.md section 7: a bin must clear this many realized YES (and,
# symmetrically, realized NO) before its observed frequency is treated as
# powered; an underpowered bin falls back to the binning-free diagnostics.
MIN_YES_PER_BIN: int = 30


class BinScheme(Enum):
    EQUAL_COUNT = "equal_count"
    EQUAL_WIDTH = "equal_width"


def bin_edges(
    p: Sequence[float] | npt.NDArray[np.float64],
    n_bins: int,
    scheme: BinScheme = BinScheme.EQUAL_COUNT,
) -> npt.NDArray[np.float64]:
    """Bin edges of length (effective_bins + 1) spanning [0, 1].

    Equal-width: `n_bins` uniform bins on [0, 1]. Equal-count: quantile edges
    of the data, de-duplicated (ties collapse adjacent edges), with the outer
    edges pinned to [0, 1] so every price in [0, 1] lands in a bin. The
    de-duplication means the returned edge count can imply fewer than `n_bins`
    bins when prices are heavily tied.
    """
    if n_bins < 1:
        raise ValueError(f"n_bins must be >= 1; got {n_bins}")
    pi = np.asarray(p, dtype=np.float64)
    if pi.size == 0:
        raise ValueError("p is empty")
    if scheme is BinScheme.EQUAL_WIDTH:
        return np.linspace(0.0, 1.0, n_bins + 1)
    # Equal-count: interior quantile edges, outer edges pinned to [0, 1].
    qs = np.linspace(0.0, 1.0, n_bins + 1)
    raw = np.quantile(pi, qs)
    raw[0] = 0.0
    raw[-1] = 1.0
    edges: npt.NDArray[np.float64] = np.unique(raw)
    if edges.size < 2:
        # All prices identical: a single degenerate [0, 1] bin.
        return np.array([0.0, 1.0], dtype=np.float64)
    return edges


def assign_bins(
    p: Sequence[float] | npt.NDArray[np.float64],
    edges: npt.NDArray[np.float64],
) -> npt.NDArray[np.int_]:
    """Assign each price to a bin index in [0, n_bins - 1].

    Bins are left-closed, right-open, except the last bin is right-closed so a
    price equal to the maximum edge lands in the final bin rather than out of
    range. Requires every price to lie within [edges[0], edges[-1]]; a price
    outside that range (a malformed feed: negative or above the max edge) is an
    error rather than being silently clamped into an end bin.
    """
    pi = np.asarray(p, dtype=np.float64)
    if edges.size < 2:
        raise ValueError("edges must have at least 2 entries")
    if pi.size and (float(pi.min()) < edges[0] or float(pi.max()) > edges[-1]):
        raise ValueError(
            "prices outside the edge range "
            f"[{float(edges[0])}, {float(edges[-1])}] "
            f"(min {float(pi.min())}, max {float(pi.max())}); "
            "a malformed price feed is not silently clamped"
        )
    n_bins = edges.size - 1
    idx = np.searchsorted(edges, pi, side="right") - 1
    return np.clip(idx, 0, n_bins - 1).astype(np.int_)


@dataclass(frozen=True)
class BinSummary:
    """Per-bin reliability counts (no intervals or tests; those compose on top)."""

    index: int
    lo_edge: float
    hi_edge: float
    n: int
    n_yes: int
    mean_p: float
    observed_freq: float
    underpowered: bool


def summarize_bins(
    p: Sequence[float] | npt.NDArray[np.float64],
    y: Sequence[int] | npt.NDArray[np.int_],
    edges: npt.NDArray[np.float64],
    min_yes_per_bin: int = MIN_YES_PER_BIN,
) -> list[BinSummary]:
    """Per-bin counts, mean price, and observed YES frequency.

    Empty bins are omitted. A bin is flagged `underpowered` when either its
    realized YES count or its realized NO count is below `min_yes_per_bin`
    (the longshot/favorite extremes are exactly where one tail is sparse).
    """
    pi = np.asarray(p, dtype=np.float64)
    yi = np.asarray(y, dtype=np.float64)
    if pi.shape != yi.shape:
        raise ValueError(f"p and y length mismatch: {pi.size} vs {yi.size}")
    idx = assign_bins(pi, edges)
    out: list[BinSummary] = []
    for b in range(edges.size - 1):
        mask = idx == b
        n = int(mask.sum())
        if n == 0:
            continue
        n_yes = int(yi[mask].sum())
        n_no = n - n_yes
        out.append(
            BinSummary(
                index=b,
                lo_edge=float(edges[b]),
                hi_edge=float(edges[b + 1]),
                n=n,
                n_yes=n_yes,
                mean_p=float(pi[mask].mean()),
                observed_freq=n_yes / n,
                underpowered=(n_yes < min_yes_per_bin or n_no < min_yes_per_bin),
            )
        )
    return out
