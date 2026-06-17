"""Locks the reuse of the pit-backtest audited statistics layer.

Pins the engine's canonical Bailey-LdP DSR example through the study's reuse
seam, so an accidental engine change that altered the reused behaviour would
fail here (METHODOLOGY section 9). It is not a re-test of the engine's own
suite; it is a contract check on the import surface this study depends on.
"""

from __future__ import annotations

import pytest

from kalshi_flb.calibration.analytics_reuse import (
    dsr,
    min_trl,
    politis_white_block_length,
    psr,
    stationary_block_bootstrap,
)


def test_dsr_pinned_bailey_ldp_example() -> None:
    # The source note pins the canonical Bailey-LdP 2014 worked example
    # (sr_hat=1.5, T=60, skew=-0.5, kurt=5, N=30, V[SR]=0.4) to DSR = 0.766
    # under the engine's published inverse-normal quantiles (ADR 0013).
    value = dsr(1.5, 60, -0.5, 5.0, 0.4, 30)
    assert value == pytest.approx(0.766, abs=1e-3)


def test_psr_is_a_probability_and_monotone_in_sr() -> None:
    a = psr(1.0, 0.0, 60, 0.0, 3.0)
    b = psr(1.5, 0.0, 60, 0.0, 3.0)
    assert 0.0 <= a <= 1.0
    assert 0.0 <= b <= 1.0
    assert b > a  # a higher Sharpe is more probably above the benchmark


def test_min_trl_positive() -> None:
    n = min_trl(1.5, 0.0, 0.05, 0.0, 3.0)
    assert n > 1.0


def test_dsr_degenerates_to_psr_at_single_trial() -> None:
    # n_effective = 1 must equal PSR against a zero benchmark (no deflation).
    assert dsr(1.2, 60, 0.0, 3.0, 0.0, 1) == pytest.approx(
        psr(1.2, 0.0, 60, 0.0, 3.0), abs=1e-12
    )


def test_stationary_bootstrap_shape_and_reproducibility() -> None:
    returns = [0.1, -0.2, 0.05, 0.0, 0.3, -0.1]
    a = stationary_block_bootstrap(returns, 5, expected_block_length=3.0, seed=42)
    b = stationary_block_bootstrap(returns, 5, expected_block_length=3.0, seed=42)
    assert len(a) == 5
    assert all(len(path) == len(returns) for path in a)
    assert a == b  # deterministic under a fixed seed


def test_politis_white_block_length_positive() -> None:
    returns = [0.1, -0.2, 0.05, 0.0, 0.3, -0.1, 0.2, -0.05, 0.15, -0.1]
    bl = politis_white_block_length(returns)
    assert bl > 0.0
