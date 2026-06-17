"""The dated Kalshi fee schedule, keyed by series ticker.

Effective Feb 5, 2026, transcribed from the official fee-schedule PDF and the
live per-series table (see reference/fee-schedule-2026-02-05.md for the
provenance and the full human-readable table). This module is the structured,
versioned coefficient table the cost model reads; its effective date is stamped
so a result traces to the schedule it was computed against.

The load-bearing facts encoded here:
- The taker fee (coefficient 0.07) applies to ALL markets except the index
  series (0.035) and the no-fee series (0).
- The maker fee is the EXCEPTION, not the rule: it is charged (coefficient
  0.0175 general, 0.00875 index) only for the explicitly listed series. Every
  other market has a FREE maker side (maker coefficient 0).
- Index series (ticker begins with INX or NASDAQ100) match by PREFIX, per the
  PDF ("any other market beginning with the INX [or NASDAQ100] ticker").

To refresh after a schedule change, update this module and the reference doc
with the new effective date and roster, and record it in CHANGELOG.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

EFFECTIVE_DATE = "2026-02-05"
SOURCE = "official PDF (reference/kalshi-fee-schedule-2026-02-05.pdf) + live page 2026-06-15"


@dataclass(frozen=True)
class FeeRule:
    """The taker and maker coefficients for a series. Maker 0 means free."""

    taker: Decimal
    maker: Decimal


_GENERAL_TAKER = Decimal("0.07")
_GENERAL_MAKER = Decimal("0.0175")
_INDEX_TAKER = Decimal("0.035")
_INDEX_MAKER = Decimal("0.00875")  # 0.035 * 0.25

# Standard markets: taker 0.07, maker FREE. The default for any unlisted series.
DEFAULT_RULE = FeeRule(taker=_GENERAL_TAKER, maker=Decimal("0"))

# Series that ADDITIONALLY charge the general maker fee (multiplier 1).
MAKER_FEE_SERIES: frozenset[str] = frozenset({
    "KXAAAGASM", "KXATPMATCH", "KXBALLONDOR", "KXBTCMAX150", "KXCPI", "KXCPIYOY",
    "KXEGGS", "KXEMMYCACTO", "KXEMMYCACTR", "KXEMMYCSERIES", "KXEMMYDACTO",
    "KXEMMYDACTR", "KXEMMYDSERIES", "KXFED", "KXFEDDECISION", "KXGDP", "KXHEISMAN",
    "KXIPO", "KXLALIGA", "KXLLM1", "KXMARMAD", "KXMENWORLDCUP", "KXMLB", "KXMLBAL",
    "KXMLBASGAME", "KXMLBGAME", "KXMLBNL", "KXNASCARRACE", "KXNBA", "KXNBAMVP",
    "KXNCAAF", "KXNCAAFACC", "KXNCAAFB10", "KXNCAAFB12", "KXNCAAFGAME",
    "KXNCAAFPLAYOFF", "KXNCAAFSEC", "KXNFLAFCCHAMP", "KXNFLAFCEAST",
    "KXNFLAFCNORTH", "KXNFLAFCSOUTH", "KXNFLAFCWEST", "KXNFLCOTY", "KXNFLCPOTY",
    "KXNFLDPOTY", "KXNFLDROTY", "KXNFLGAME", "KXNFLMVP", "KXNFLNFCCHAMP",
    "KXNFLNFCEAST", "KXNFLNFCNORTH", "KXNFLNFCSOUTH", "KXNFLNFCWEST", "KXNFLOPOTY",
    "KXNFLOROTY", "KXNHL", "KXPAYROLLS", "KXPGARYDER", "KXPGASOLHEIM", "KXPGATOUR",
    "KXRATECUTCOUNT", "KXSB", "KXSUPERBOWLHEADLINE", "KXU3", "KXUCL", "KXWCGAME",
    "KXWNBA", "KXWNBAGAME", "KXWTAMATCH",
})

# Series charged no fee on either side.
NO_FEE_SERIES: frozenset[str] = frozenset({
    "KXBTCY", "KXCITRINI", "KXDOED", "KXELECTIRAN", "KXETHY", "KXGAMBLINGREPEAL",
    "KXGREENLAND", "KXIRANDEMOCRACY", "KXLAYOFFSYINFO", "KXPAHLAVIHEAD",
})

# Index series match by ticker prefix (per the PDF).
_INDEX_PREFIXES = ("KXINX", "KXNASDAQ100")
# The two index series that additionally charge a maker fee.
_INDEX_MAKER_SERIES = ("KXINXY", "KXNASDAQ100Y")

_NO_FEE_RULE = FeeRule(taker=Decimal("0"), maker=Decimal("0"))
_GENERAL_MAKER_RULE = FeeRule(taker=_GENERAL_TAKER, maker=_GENERAL_MAKER)
_INDEX_TAKER_ONLY_RULE = FeeRule(taker=_INDEX_TAKER, maker=Decimal("0"))
_INDEX_WITH_MAKER_RULE = FeeRule(taker=_INDEX_TAKER, maker=_INDEX_MAKER)


def rule_for_series(series_ticker: str | None) -> FeeRule:
    """Return the fee rule for a SERIES ticker (not a market ticker).

    Resolution order: no-fee series, then index-prefix series (with the two
    index series that also charge a maker fee), then explicit maker-fee series,
    then the standard default (taker 0.07, maker free). A None or unlisted
    series resolves to the default.
    """
    if series_ticker is None:
        return DEFAULT_RULE
    if series_ticker in NO_FEE_SERIES:
        return _NO_FEE_RULE
    for prefix in _INDEX_PREFIXES:
        if series_ticker.startswith(prefix):
            if any(series_ticker.startswith(mp) for mp in _INDEX_MAKER_SERIES):
                return _INDEX_WITH_MAKER_RULE
            return _INDEX_TAKER_ONLY_RULE
    if series_ticker in MAKER_FEE_SERIES:
        return _GENERAL_MAKER_RULE
    return DEFAULT_RULE
