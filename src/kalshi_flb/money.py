"""Decimal parsing for Kalshi money and size fields.

The live Kalshi API returns prices as decimal strings in dollars (the
`*_dollars` fields, for example `last_price_dollars = "0.0100"`) and sizes
as fixed-point decimal strings (the `*_fp` fields, for example
`volume_fp = "483.50"`, since fractional trading is enabled). Cent-level
precision matters for the fee model, so every monetary value is parsed to
`decimal.Decimal` and never to `float`. See the microstructure note's
"Live-API verification" section for the field inventory.
"""

from __future__ import annotations

from decimal import Decimal


def parse_dollars(value: str | float | int | None) -> Decimal | None:
    """Parse a Kalshi `*_dollars` field to a Decimal in dollars.

    Returns None when the field is absent, null, or an empty string (the live
    API returns present-but-empty money fields on unsettled markets rather
    than omitting the key). Accepts the string form the API returns; passing
    a float is supported only via its string representation to avoid binary
    float contamination.
    """
    if value is None or value == "":
        return None
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def parse_fp(value: str | float | int | None) -> Decimal | None:
    """Parse a Kalshi `*_fp` fixed-point field (a size) to a Decimal.

    Sizes can be fractional (fractional trading is enabled), so the result
    is a Decimal, not an int. Returns None when absent, null, or an empty
    string.
    """
    if value is None or value == "":
        return None
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def dollars_to_cents(dollars: Decimal) -> Decimal:
    """Convert a dollar amount to cents (exact, no rounding)."""
    return dollars * Decimal(100)
