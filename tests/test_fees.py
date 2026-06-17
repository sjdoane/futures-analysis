"""Known-trade fee tests against the confirmed Feb 5, 2026 schedule.

Guards the load-bearing cost model. Expected values are hand-computed from
`round_up_to_cent(k*C*P*(1-P))`, with the schedule's key structural fact:
the maker fee is the exception, not the rule, so standard markets have a FREE
maker side and only the listed series charge maker fees.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from kalshi_flb.fees import Side, fee_for_fill, fee_for_order


def D(x: str) -> Decimal:
    return Decimal(x)


@pytest.mark.parametrize(
    "contracts, price, side, series, expected",
    [
        # taker general (any unlisted series): 0.07
        ("1", "0.50", Side.TAKER, None, "0.02"),
        ("1", "0.05", Side.TAKER, None, "0.01"),
        ("100", "0.50", Side.TAKER, None, "1.75"),
        ("100", "0.05", Side.TAKER, None, "0.34"),
        # taker is unchanged on a maker-fee series
        ("100", "0.50", Side.TAKER, "KXNFLGAME", "1.75"),
        # maker is FREE on standard / unlisted markets (the key structural fact)
        ("100", "0.50", Side.MAKER, None, "0.00"),
        ("100", "0.50", Side.MAKER, "KXSOMETHINGUNLISTED", "0.00"),
        # maker 0.0175 ONLY on a listed maker-fee series
        ("1", "0.50", Side.MAKER, "KXCPI", "0.01"),
        ("100", "0.50", Side.MAKER, "KXCPI", "0.44"),
        # index series (prefix): taker 0.035
        ("100", "0.50", Side.TAKER, "KXINXU", "0.88"),
        ("100", "0.50", Side.TAKER, "KXNASDAQ100", "0.88"),
        # index taker-only series have a FREE maker side
        ("100", "0.50", Side.MAKER, "KXINXU", "0.00"),
        # the two index series that DO charge a maker fee: 0.00875
        ("100", "0.50", Side.TAKER, "KXINXY", "0.88"),
        ("100", "0.50", Side.MAKER, "KXINXY", "0.22"),
        ("100", "0.50", Side.MAKER, "KXNASDAQ100Y", "0.22"),
        # no-fee series: both sides zero
        ("100", "0.50", Side.TAKER, "KXBTCY", "0.00"),
        ("100", "0.50", Side.MAKER, "KXBTCY", "0.00"),
    ],
)
def test_known_fee_to_the_cent(
    contracts: str, price: str, side: Side, series: str | None, expected: str
) -> None:
    assert fee_for_fill(D(contracts), D(price), side, series) == D(expected)


def test_per_fill_rounding_exceeds_aggregate() -> None:
    """Ten 10-lot fills at 0.05 pay more than one 100-lot, due to per-fill ceiling."""
    one_shot = fee_for_fill(D("100"), D("0.05"), Side.TAKER)
    ten_fills = fee_for_order([(D("10"), D("0.05"))] * 10, Side.TAKER)
    assert one_shot == D("0.34")
    assert ten_fills == D("0.40")  # 10 * ceil(0.03325) = 10 * 0.04
    assert ten_fills > one_shot


def test_free_maker_has_no_one_cent_floor() -> None:
    """A zero coefficient yields zero, not a spurious 1-cent rounded-up floor."""
    assert fee_for_fill(D("1"), D("0.05"), Side.MAKER, None) == D("0.00")
    assert fee_for_order([(D("10"), D("0.05"))] * 10, Side.MAKER, None) == D("0.00")


def test_index_prefix_not_substring() -> None:
    """Index coefficient applies by ticker prefix, not an internal substring."""
    general = fee_for_fill(D("100"), D("0.50"), Side.TAKER, None)  # 1.75
    # a ticker that merely CONTAINS "INX" internally is NOT an index series
    assert fee_for_fill(D("100"), D("0.50"), Side.TAKER, "KXSPINX") == general
    assert fee_for_fill(D("100"), D("0.50"), Side.TAKER, "KXWINX") == general


def test_fee_symmetric_around_half() -> None:
    assert fee_for_fill(D("100"), D("0.20"), Side.TAKER) == fee_for_fill(
        D("100"), D("0.80"), Side.TAKER
    )


def test_invalid_inputs_raise() -> None:
    with pytest.raises(ValueError):
        fee_for_fill(D("1"), D("1.5"), Side.TAKER)
    with pytest.raises(ValueError):
        fee_for_fill(D("-1"), D("0.5"), Side.TAKER)


def test_schedule_effective_date_is_stamped() -> None:
    from kalshi_flb.fee_schedule import EFFECTIVE_DATE

    assert EFFECTIVE_DATE == "2026-02-05"
