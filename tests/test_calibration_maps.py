"""Tests for the isotonic regression and lowess calibration maps."""

from __future__ import annotations

import numpy as np
import pytest

from kalshi_flb.calibration.maps import (
    _pava_nondecreasing,
    isotonic_calibration,
    lowess,
)


def test_pava_pools_adjacent_violators() -> None:
    # PAVA on y=[3,1,2] pools to the common mean 2 everywhere:
    #  3,1 violate -> mean 2 ; then 2 vs 2 ok -> [2,2,2]. (Tested on the raw
    #  PAVA, not the calibration map, whose predict clips to [0,1].)
    out = _pava_nondecreasing(np.array([3.0, 1.0, 2.0]), np.array([1.0, 1.0, 1.0]))
    assert out.tolist() == pytest.approx([2.0, 2.0, 2.0], abs=1e-12)


def test_pava_weighted_pool() -> None:
    # Weighted: y=[1,0], w=[3,1] -> pooled mean (1*3 + 0*1)/4 = 0.75 everywhere.
    out = _pava_nondecreasing(np.array([1.0, 0.0]), np.array([3.0, 1.0]))
    assert out.tolist() == pytest.approx([0.75, 0.75], abs=1e-12)


def test_isotonic_calibration_clips_to_probability_range() -> None:
    # A calibration map is a probability, so predict clips to [0, 1]; the raw
    # PAVA value 2.0 (from out-of-range outcomes) clamps to 1.0.
    m = isotonic_calibration([0.1, 0.2, 0.3], [3.0, 1.0, 2.0])
    assert m.predict([0.2]) == pytest.approx([1.0], abs=1e-12)


def test_isotonic_already_monotone_is_unchanged() -> None:
    m = isotonic_calibration([0.1, 0.2, 0.3, 0.4], [0, 0, 1, 1])
    # Knot values are the data; interpolation between 0.2->0 and 0.3->1 is 0.5.
    assert float(m.predict([0.25])[0]) == pytest.approx(0.5, abs=1e-12)
    assert float(m.predict([0.15])[0]) == pytest.approx(0.0, abs=1e-12)
    assert float(m.predict([0.35])[0]) == pytest.approx(1.0, abs=1e-12)


def test_isotonic_clamps_outside_fitting_range() -> None:
    m = isotonic_calibration([0.2, 0.4, 0.6], [0.0, 0.5, 1.0])
    assert float(m.predict([0.0])[0]) == pytest.approx(0.0, abs=1e-12)  # below x[0]
    assert float(m.predict([1.0])[0]) == pytest.approx(1.0, abs=1e-12)  # above x[-1]


def test_isotonic_output_is_nondecreasing() -> None:
    rng = np.random.default_rng(1)
    x = np.sort(rng.uniform(size=200))
    y = (rng.uniform(size=200) < x).astype(float)  # monotone-in-expectation
    m = isotonic_calibration(x, y)
    g = m.predict(x)
    assert np.all(np.diff(g) >= -1e-12)
    assert np.all((g >= 0.0) & (g <= 1.0))


def test_isotonic_weighted_average_of_a_block() -> None:
    # Violators [1,0,0] at distinct x pool to (1+0+0)/3 = 1/3 everywhere.
    m = isotonic_calibration([0.1, 0.2, 0.3], [1.0, 0.0, 0.0])
    assert float(m.predict([0.2])[0]) == pytest.approx(1.0 / 3.0, abs=1e-12)


def test_lowess_recovers_a_line_exactly() -> None:
    # Local linear regression reproduces an exactly-linear function regardless
    # of the weights, so lowess(x, 2x) == 2x to machine precision.
    x = [0.0, 1.0, 2.0, 3.0, 4.0, 5.0]
    y = [2.0 * v for v in x]
    out = lowess(x, y, frac=0.5)
    assert out == pytest.approx(y, abs=1e-9)


def test_lowess_constant_y_is_constant() -> None:
    x = [0.1, 0.3, 0.5, 0.7, 0.9]
    out = lowess(x, [0.4] * 5, frac=0.6)
    assert out == pytest.approx([0.4] * 5, abs=1e-9)


def test_lowess_smooths_noise_toward_trend() -> None:
    rng = np.random.default_rng(2)
    x = np.linspace(0.0, 1.0, 100)
    y = x + rng.normal(scale=0.1, size=100)
    out = lowess(x, y, frac=0.5, n_iter=3)
    # The smoothed series tracks the x trend more tightly than the raw y.
    assert float(np.corrcoef(out, x)[0, 1]) > float(np.corrcoef(y, x)[0, 1])
    # And it is smoother (smaller successive jumps) than the raw series.
    assert float(np.mean(np.abs(np.diff(out)))) < float(np.mean(np.abs(np.diff(y))))


def test_lowess_preserves_input_order() -> None:
    # Unsorted input: output aligns to input positions, not sorted order.
    x = [3.0, 1.0, 2.0, 0.0]
    y = [6.0, 2.0, 4.0, 0.0]
    out = lowess(x, y, frac=1.0)
    assert out == pytest.approx(y, abs=1e-9)
