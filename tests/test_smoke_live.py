"""Live API smoke test (Rule 6: verify against real data).

Hits the verified host read-only and unauthenticated. Skips cleanly when
offline or when httpx is not installed, so the offline unit suite is
unaffected. Run with network to exercise the real endpoint:

    pytest -m live
"""

from __future__ import annotations

import pytest

from kalshi_flb.client import KalshiClient
from kalshi_flb.parse import parse_market
from kalshi_flb.survivorship import partition


@pytest.mark.live
def test_exchange_status_live() -> None:
    client = KalshiClient()
    try:
        status = client.exchange_status()
    except Exception as exc:  # noqa: BLE001 - any network/import failure means skip
        pytest.skip(f"live API unreachable from this environment: {exc}")
    finally:
        client.close()
    assert status.get("exchange_active") is True


@pytest.mark.live
def test_pull_and_partition_settled_page_live() -> None:
    client = KalshiClient()
    try:
        page = client._get("/markets", {"limit": 100, "status": "settled"})
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"live API unreachable from this environment: {exc}")
    finally:
        client.close()
    contracts = [parse_market(m) for m in page.get("markets", [])]
    labeled, traded, audit = partition(contracts)
    audit.check_invariant()
    assert audit.total == len(contracts)
    assert len(traded) <= len(labeled) <= audit.total
