"""Client retry/backoff tests (no network, no real sleep)."""

from __future__ import annotations

from typing import Any

import pytest

import kalshi_flb.client as client_mod
from kalshi_flb.client import KalshiClient, _retry_wait


class FakeResp:
    def __init__(self, status_code: int, json_data: dict[str, Any]) -> None:
        self.status_code = status_code
        self._json = json_data
        self.headers: dict[str, str] = {}

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def json(self) -> dict[str, Any]:
        return self._json


class FakeHTTP:
    def __init__(self, responses: list[FakeResp]) -> None:
        self._responses = list(responses)
        self.gets = 0

    def get(self, url: str, params: Any = None, headers: Any = None) -> FakeResp:
        self.gets += 1
        return self._responses.pop(0)


def test_retry_wait_honors_retry_after_then_backoff() -> None:
    assert _retry_wait("3", 0) == 3.0
    assert _retry_wait(None, 0) == 1.0
    assert _retry_wait(None, 3) == 8.0
    assert _retry_wait(None, 10) == 30.0  # capped


def test_get_retries_on_429_then_succeeds(monkeypatch: pytest.MonkeyPatch) -> None:
    slept: list[float] = []
    monkeypatch.setattr(client_mod, "_sleep", lambda s: slept.append(s))
    c = KalshiClient()
    c._client = FakeHTTP([FakeResp(429, {}), FakeResp(200, {"ok": True})])
    result = c._get("/exchange/status")
    assert result == {"ok": True}
    assert len(slept) == 1  # slept once between the 429 and the 200


def test_get_raises_after_exhausting_retries(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(client_mod, "_sleep", lambda s: None)
    c = KalshiClient(max_retries=2)
    c._client = FakeHTTP([FakeResp(429, {}), FakeResp(429, {}), FakeResp(429, {})])
    with pytest.raises(RuntimeError):
        c._get("/exchange/status")


def test_iter_markets_stops_on_null_cursor() -> None:
    c = KalshiClient()
    c._client = FakeHTTP([FakeResp(200, {"markets": [{"ticker": "A"}], "cursor": None})])
    out = list(c.iter_markets())
    assert [m["ticker"] for m in out] == ["A"]


def test_iter_markets_stops_on_repeated_cursor_without_dropping_pages() -> None:
    """A server echoing the cursor must not loop forever, and the echoed page
    is still yielded (markets are emitted before the cursor is inspected)."""
    c = KalshiClient()
    c._client = FakeHTTP([
        FakeResp(200, {"markets": [{"ticker": "A"}], "cursor": "C1"}),
        FakeResp(200, {"markets": [{"ticker": "B"}], "cursor": "C1"}),  # echo -> stop
    ])
    out = list(c.iter_markets())
    assert [m["ticker"] for m in out] == ["A", "B"]  # both pages yielded, no IndexError
