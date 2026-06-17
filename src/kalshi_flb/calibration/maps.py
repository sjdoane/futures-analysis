"""Nonparametric calibration maps: isotonic regression and lowess.

Implements `docs/research/sources/calibration-and-validation-stats.md` section
1.3.

- Isotonic regression (pool-adjacent-violators) is the monotone calibration map
  and the eventual trading map: monotone is the right inductive bias for the
  FLB and it minimizes Brier loss on the fitting set subject to monotonicity.
  It is fit ONLY on training data and applied unchanged out-of-sample (the map
  leak in METHODOLOGY section 3.2); this module is the estimator, the
  walk-forward harness owns the train/test discipline.
- Lowess (Cleveland 1979) is a smooth, assumption-light overlay that does NOT
  impose monotonicity, so a non-monotone kink in the reliability diagram stays
  visible rather than being flattened by isotonic.

Both are pure transcriptions of their defining algorithms, tested against
hand-computable cases.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt


def _pava_nondecreasing(
    y: npt.NDArray[np.float64], w: npt.NDArray[np.float64]
) -> npt.NDArray[np.float64]:
    """Weighted pool-adjacent-violators for a nondecreasing fit (y pre-sorted by x).

    Returns the fitted values aligned to the input order. Blocks carry their
    weighted mean, total weight, and member count; a new point is merged
    leftward while it would violate monotonicity.
    """
    blocks: list[list[float]] = []  # [weighted_mean, total_weight, count]
    for yi, wi in zip(y.tolist(), w.tolist(), strict=True):
        val = float(yi)
        weight = float(wi)
        count = 1
        while blocks and blocks[-1][0] > val:
            pv, pw, pc = blocks.pop()
            val = (pv * pw + val * weight) / (pw + weight)
            weight = pw + weight
            count = int(pc) + count
        blocks.append([val, weight, float(count)])
    fitted = np.empty(y.size, dtype=np.float64)
    i = 0
    for block_val, _block_weight, block_count in blocks:
        c = int(block_count)
        fitted[i : i + c] = block_val
        i += c
    return fitted


@dataclass(frozen=True)
class IsotonicCalibrationMap:
    """A fitted monotone price-to-frequency map with out-of-sample prediction.

    `x` are the sorted fitting prices and `g` the nondecreasing fitted YES
    rates. `predict` interpolates linearly between fitted knots and clamps
    outside the fitted range to the end values (a monotone step extended flat),
    keeping every prediction in [0, 1].
    """

    x: npt.NDArray[np.float64]
    g: npt.NDArray[np.float64]

    def predict(
        self, prices: Sequence[float] | npt.NDArray[np.float64]
    ) -> npt.NDArray[np.float64]:
        q = np.asarray(prices, dtype=np.float64)
        # np.interp clamps to g[0] / g[-1] outside [x[0], x[-1]] by default.
        out = np.interp(q, self.x, self.g)
        return np.clip(out, 0.0, 1.0)


def isotonic_calibration(
    p: Sequence[float] | npt.NDArray[np.float64],
    y: Sequence[int] | npt.NDArray[np.int_],
    weights: Sequence[float] | npt.NDArray[np.float64] | None = None,
) -> IsotonicCalibrationMap:
    """Fit a monotone-nondecreasing isotonic calibration map of price -> YES rate.

    Sorts by price, runs weighted PAVA, and collapses ties at identical prices
    to a single knot (the weighted mean of the fitted values there), so the
    returned map is a clean monotone interpolant.
    """
    pi = np.asarray(p, dtype=np.float64)
    yi = np.asarray(y, dtype=np.float64)
    if pi.shape != yi.shape:
        raise ValueError(f"p and y length mismatch: {pi.size} vs {yi.size}")
    if pi.size == 0:
        raise ValueError("p is empty")
    if weights is None:
        w = np.ones(pi.size, dtype=np.float64)
    else:
        w = np.asarray(weights, dtype=np.float64)
        if w.shape != pi.shape:
            raise ValueError("weights length mismatch")
        if np.any(w <= 0.0):
            raise ValueError("weights must be positive")

    order = np.argsort(pi, kind="stable")
    xs = pi[order]
    ys = yi[order]
    ws = w[order]
    fitted = _pava_nondecreasing(ys, ws)

    # Collapse duplicate prices to one knot (weighted mean of the fitted block).
    uniq, inverse = np.unique(xs, return_inverse=True)
    knot_g = np.empty(uniq.size, dtype=np.float64)
    for k in range(uniq.size):
        m = inverse == k
        knot_g[k] = float(np.average(fitted[m], weights=ws[m]))
    # Enforce nondecreasing across knots against floating drift from averaging.
    knot_g = np.maximum.accumulate(knot_g)
    return IsotonicCalibrationMap(x=uniq, g=knot_g)


def lowess(
    p: Sequence[float] | npt.NDArray[np.float64],
    y: Sequence[int] | npt.NDArray[np.float64],
    frac: float = 0.3,
    n_iter: int = 3,
) -> npt.NDArray[np.float64]:
    """Cleveland (1979) lowess smoother evaluated at the input points.

    Local weighted linear regression with tricube neighborhood weights and
    `n_iter` local-fit passes: the first un-robustified, then `n_iter - 1`
    bisquare robustness reweightings (so `n_iter=3` applies 2 reweightings,
    matching the statsmodels convention of `it` reweightings over `it + 1`
    fits). `frac` is the span (fraction of points in each local neighborhood).
    Returns the smoothed YES-rate estimate at each input price, aligned to input
    order. A non-monotone fit is allowed (that is the point: it does not impose
    the isotonic shape).
    """
    pi = np.asarray(p, dtype=np.float64)
    yi = np.asarray(y, dtype=np.float64)
    if pi.shape != yi.shape:
        raise ValueError(f"p and y length mismatch: {pi.size} vs {yi.size}")
    n = int(pi.size)
    if n < 2:
        raise ValueError("lowess needs at least 2 points")
    if not (0.0 < frac <= 1.0):
        raise ValueError(f"frac must be in (0, 1]; got {frac}")
    if n_iter < 1:
        raise ValueError(f"n_iter must be >= 1; got {n_iter}")

    order = np.argsort(pi, kind="stable")
    xs = pi[order]
    ys = yi[order]
    r = max(2, int(math.ceil(frac * n)))

    fitted = np.zeros(n, dtype=np.float64)
    robustness = np.ones(n, dtype=np.float64)
    for _ in range(n_iter):
        for i in range(n):
            dist = np.abs(xs - xs[i])
            # Distance to the r-th nearest neighbour sets the local bandwidth.
            h = np.partition(dist, r - 1)[r - 1]
            if h <= 0.0:
                # Degenerate (ties at this x): use the smallest positive span.
                positive = dist[dist > 0.0]
                h = float(positive.min()) if positive.size else 1.0
            u = np.clip(dist / h, 0.0, 1.0)
            tricube = (1.0 - u**3) ** 3
            wts = tricube * robustness
            sw = float(wts.sum())
            if sw <= 0.0:
                fitted[i] = float(ys[i])
                continue
            # Weighted linear regression of y on x at point i.
            mx = float(np.sum(wts * xs) / sw)
            my = float(np.sum(wts * ys) / sw)
            dx = xs - mx
            sxx = float(np.sum(wts * dx * dx))
            if sxx <= 1e-12:
                fitted[i] = my
            else:
                sxy = float(np.sum(wts * dx * (ys - my)))
                b = sxy / sxx
                fitted[i] = my + b * (xs[i] - mx)
        residuals = ys - fitted
        s = float(np.median(np.abs(residuals)))
        if s <= 0.0:
            break  # an exact fit: no robustness reweighting needed
        bisquare = np.clip(residuals / (6.0 * s), -1.0, 1.0)
        robustness = (1.0 - bisquare**2) ** 2

    out = np.empty(n, dtype=np.float64)
    out[order] = fitted
    return out
