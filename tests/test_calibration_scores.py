"""Tests for Brier, the Murphy decomposition, and ECE/MCE, hand-computed.

The Murphy identity BS = REL - RES + UNC is exact for discrete forecasts, so a
two-value forecast set gives clean hand values with a zero residual.
"""

from __future__ import annotations

import pytest

from kalshi_flb.calibration.binning import BinScheme
from kalshi_flb.calibration.scores import (
    brier_score,
    expected_calibration_error,
    murphy_decomposition,
)

# A two-value forecast set, 5 contracts at p=0.2 and 5 at p=0.8.
#  0.2 group: 2 YES of 5 (observed 0.4) ; 0.8 group: 4 YES of 5 (observed 0.8).
_P = [0.2, 0.2, 0.2, 0.2, 0.2, 0.8, 0.8, 0.8, 0.8, 0.8]
_Y = [1, 1, 0, 0, 0, 1, 1, 1, 1, 0]


def test_brier_hand_value() -> None:
    # p=[0.8,0.3], y=[1,0]: ((0.8-1)^2 + (0.3-0)^2)/2 = (0.04+0.09)/2 = 0.065.
    assert brier_score([0.8, 0.3], [1, 0]) == pytest.approx(0.065, abs=1e-12)


def test_murphy_decomposition_discrete_exact() -> None:
    # o_bar = 6/10 = 0.6, UNC = 0.6*0.4 = 0.24.
    # REL = (1/10)[5*(0.2-0.4)^2 + 5*(0.8-0.8)^2] = (1/10)(5*0.04) = 0.02
    # RES = (1/10)[5*(0.4-0.6)^2 + 5*(0.8-0.6)^2] = (1/10)(0.2+0.2) = 0.04
    # BS  = (2*0.64 + 3*0.04 + 4*0.04 + 1*0.64)/10 = (1.28+0.12+0.16+0.64)/10 = 0.22
    # identity: REL - RES + UNC = 0.02 - 0.04 + 0.24 = 0.22 = BS ; residual = 0.
    m = murphy_decomposition(_P, _Y, n_bins=10, scheme=BinScheme.EQUAL_WIDTH)
    assert m.uncertainty == pytest.approx(0.24, abs=1e-12)
    assert m.reliability == pytest.approx(0.02, abs=1e-12)
    assert m.resolution == pytest.approx(0.04, abs=1e-12)
    assert m.brier == pytest.approx(0.22, abs=1e-12)
    assert m.residual == pytest.approx(0.0, abs=1e-12)
    assert m.n_bins_effective == 2


def test_murphy_identity_holds_approximately_on_continuous() -> None:
    import numpy as np

    rng = np.random.default_rng(0)
    p = rng.uniform(0.02, 0.98, 4000)
    y = (rng.uniform(size=4000) < p).astype(int)
    m = murphy_decomposition(p, y, n_bins=15)
    reconstructed = m.reliability - m.resolution + m.uncertainty + m.residual
    assert reconstructed == pytest.approx(m.brier, abs=1e-12)


def test_ece_mce_hand_value() -> None:
    # Equal-width bins isolate 0.2 and 0.8.
    #  0.2 bin: conf 0.2, acc 0.4, gap 0.2, weight 5/10
    #  0.8 bin: conf 0.8, acc 0.8, gap 0.0, weight 5/10
    #  ECE = 0.5*0.2 + 0.5*0.0 = 0.1 ; MCE = 0.2.
    ce = expected_calibration_error(_P, _Y, n_bins=10, scheme=BinScheme.EQUAL_WIDTH)
    assert ce.ece == pytest.approx(0.1, abs=1e-12)
    assert ce.mce == pytest.approx(0.2, abs=1e-12)
    assert ce.n_bins_effective == 2


def test_brier_empty_raises() -> None:
    with pytest.raises(ValueError):
        brier_score([], [])
