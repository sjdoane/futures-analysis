"""Time-to-resolution (horizon) bands, frozen in PRE_REGISTRATION.md section 3.

The horizon band is defined by the lead time between the entry decision and
`close_time`. Bands are half-open intervals so every positive lead time maps
to exactly one band. A non-positive lead time (entry at or after close) is
invalid for this study and raises, because the entry-time model requires
entry strictly before close.
"""

from __future__ import annotations

from datetime import timedelta
from enum import Enum


class HorizonBand(Enum):
    H1 = "(0, 1h]"
    H2 = "(1h, 1d]"
    H3 = "(1d, 1w]"
    H4 = "(1w, 1m]"
    H5 = "(>1m)"


_ONE_HOUR = timedelta(hours=1)
_ONE_DAY = timedelta(days=1)
_ONE_WEEK = timedelta(weeks=1)
_ONE_MONTH = timedelta(days=30)  # frozen: one month := 30 days


def band_for_lead_time(lead_time: timedelta) -> HorizonBand:
    """Map the lead time before close to a frozen horizon band.

    Raises ValueError for a non-positive lead time (entry must be strictly
    before close).
    """
    if lead_time <= timedelta(0):
        raise ValueError(
            f"lead_time must be positive (entry before close); got {lead_time}"
        )
    if lead_time <= _ONE_HOUR:
        return HorizonBand.H1
    if lead_time <= _ONE_DAY:
        return HorizonBand.H2
    if lead_time <= _ONE_WEEK:
        return HorizonBand.H3
    if lead_time <= _ONE_MONTH:
        return HorizonBand.H4
    return HorizonBand.H5
