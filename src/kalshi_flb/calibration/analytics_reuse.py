"""Re-export of the audited statistics layer, vendored from the engine.

METHODOLOGY section 9 reuses the pit-backtest engine's audited analytics rather
than reimplementing them. The two modules are pure standard library, so they are
vendored verbatim (with provenance) as `_engine_sharpe.py` and
`_engine_bootstrap.py`, and this module is the single import seam. A test pins
the canonical Bailey and Lopez de Prado example here, locking the vendored
behaviour against an accidental edit.

Reused, unchanged:
- `psr`, `dsr`, `min_trl` (PSR / DSR / MinTRL; ADR 0013, the Wald-form variance
  convention). Used for the single-strategy honesty metrics in Phase 4 and
  wired here so the reuse is established and tested in Phase 2.
- `stationary_block_bootstrap`, `politis_white_block_length` (the resampling
  engine for the Phase 4 reality check / SPA over the per-period return panel).

NOT reused for the Phase 2 cross-sectional edge interval: the stationary block
bootstrap models serial dependence in a time-ordered return series, which is the
Phase 4 object. The Phase 2 edge is a cross-sectional mean over markets with
EVENT-cluster dependence, so its interval uses the cluster-robust / cluster
bootstrap methods in `intervals.py`, not this time-series bootstrap.
"""

from __future__ import annotations

from kalshi_flb.calibration._engine_bootstrap import (
    politis_white_block_length,
    stationary_block_bootstrap,
)
from kalshi_flb.calibration._engine_sharpe import dsr, min_trl, psr

__all__ = [
    "dsr",
    "min_trl",
    "politis_white_block_length",
    "psr",
    "stationary_block_bootstrap",
]
