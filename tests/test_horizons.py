"""Horizon-band boundary tests (PRE_REGISTRATION.md section 3, frozen bands)."""

from __future__ import annotations

from datetime import timedelta

import pytest

from kalshi_flb.horizons import HorizonBand, band_for_lead_time


def test_band_boundaries_are_half_open() -> None:
    assert band_for_lead_time(timedelta(seconds=1)) is HorizonBand.H1
    assert band_for_lead_time(timedelta(hours=1)) is HorizonBand.H1            # upper-closed
    assert band_for_lead_time(timedelta(hours=1, seconds=1)) is HorizonBand.H2  # lower-open
    assert band_for_lead_time(timedelta(days=1)) is HorizonBand.H2
    assert band_for_lead_time(timedelta(days=1, seconds=1)) is HorizonBand.H3
    assert band_for_lead_time(timedelta(weeks=1)) is HorizonBand.H3
    assert band_for_lead_time(timedelta(weeks=1, seconds=1)) is HorizonBand.H4


def test_thirty_day_month_convention() -> None:
    # one month is frozen as exactly 30 days
    assert band_for_lead_time(timedelta(days=30)) is HorizonBand.H4
    assert band_for_lead_time(timedelta(days=30, seconds=1)) is HorizonBand.H5
    assert band_for_lead_time(timedelta(days=400)) is HorizonBand.H5


def test_non_positive_lead_time_raises() -> None:
    with pytest.raises(ValueError):
        band_for_lead_time(timedelta(0))
    with pytest.raises(ValueError):
        band_for_lead_time(timedelta(hours=-1))
