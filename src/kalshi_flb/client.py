"""Read-only Kalshi Trade API v2 client.

Pulls resolved markets, the historical cutoff, and candlesticks. Read-only
public market data is accessible unauthenticated; an optional API key (RSA
key id plus PEM private key) raises the rate tier and is signed per request.
The base host defaults to the verified-working `api.elections.kalshi.com`
(see the microstructure note; `api.kalshi.com` does not resolve).

`httpx` and `cryptography` are imported lazily inside the methods that need
them, so this module (and the pure routing helper below) import without
those dependencies installed, which keeps the offline unit tests dependency
free.
"""

from __future__ import annotations

import base64
import time
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlsplit

DEFAULT_BASE_URL = "https://api.elections.kalshi.com/trade-api/v2"

# Indirection so tests can monkeypatch the sleep without real delay.
_sleep = time.sleep


_MAX_BACKOFF = 30.0


def _retry_wait(retry_after: str | None, attempt: int) -> float:
    """Seconds to wait before retrying a 429, honoring Retry-After if given.

    A server-supplied Retry-After is capped at `_MAX_BACKOFF` so a hostile or
    misconfigured header (for example `Retry-After: 86400`) cannot hang a run.
    The HTTP-date form of Retry-After is not parsed; it falls through to the
    exponential backoff.
    """
    if retry_after is not None and retry_after.isdigit():
        return min(float(retry_after), _MAX_BACKOFF)
    return min(2.0**attempt, _MAX_BACKOFF)


def cutoff_date_to_ts(market_settled_ts: str) -> int:
    """Convert the `GET /historical/cutoff` date to its boundary epoch second.

    The live cutoff (`market_settled_ts`) is a date (for example
    `2026-04-16T00:00:00Z`); markets settled strictly before midnight UTC of
    that date are served only by the `/historical/*` endpoints. This returns
    that midnight-UTC epoch second so it can be passed directly to
    `plan_settled_routing` as the first second served by the live endpoints.
    """
    dt = datetime.fromisoformat(market_settled_ts)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return int(dt.timestamp())


@dataclass(frozen=True)
class RoutingSegment:
    """One segment of a settled-window pull, against live or historical."""

    historical: bool
    min_ts: int
    max_ts: int


def plan_settled_routing(
    cutoff_ts: int, window_min_ts: int, window_max_ts: int
) -> list[RoutingSegment]:
    """Split a [min, max] settled-time window at the historical cutoff.

    Markets settled strictly before `cutoff_ts` are served only by the
    `/historical/*` endpoints; at or after the cutoff by the live endpoints.
    Returns the (up to two) segments to query, in chronological order. This
    is the pure core of the routing decision (METHODOLOGY 3.3), unit-tested
    without any network.
    """
    if window_min_ts > window_max_ts:
        raise ValueError("window_min_ts must be <= window_max_ts")
    segments: list[RoutingSegment] = []
    if window_min_ts < cutoff_ts:
        segments.append(
            RoutingSegment(
                historical=True,
                min_ts=window_min_ts,
                max_ts=min(window_max_ts, cutoff_ts - 1),
            )
        )
    if window_max_ts >= cutoff_ts:
        segments.append(
            RoutingSegment(
                historical=False,
                min_ts=max(window_min_ts, cutoff_ts),
                max_ts=window_max_ts,
            )
        )
    return segments


def candlesticks_path(series_ticker: str, ticker: str, historical: bool) -> str:
    """Build the candlesticks endpoint path, routed live vs historical.

    The live path nests under the series; the historical path does NOT carry a
    series segment. Pure so the routing is unit-tested without any network.
    """
    if historical:
        return f"/historical/markets/{ticker}/candlesticks"
    return f"/series/{series_ticker}/markets/{ticker}/candlesticks"


class KalshiClient:
    """A thin read-only client over the Kalshi v2 market-data endpoints."""

    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        api_key_id: str | None = None,
        private_key_pem: bytes | None = None,
        timeout: float = 30.0,
        max_retries: int = 5,
        request_delay: float = 0.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self._api_key_id = api_key_id
        self._private_key_pem = private_key_pem
        self._timeout = timeout
        self._max_retries = max_retries
        # A politeness delay before each request, to leave rate-limit headroom
        # for any other consumer sharing the key (the live trading bot).
        self._request_delay = request_delay
        self._client: Any | None = None

    def _http(self) -> Any:
        if self._client is None:
            import httpx  # lazy

            self._client = httpx.Client(timeout=self._timeout)
        return self._client

    def _auth_headers(self, method: str, path: str) -> dict[str, str]:
        """Sign a request with RSA-PSS if a key is configured, else empty.

        The signed message is `timestamp_ms + METHOD + path` (path without
        query string), per the Kalshi auth docs.
        """
        if self._api_key_id is None or self._private_key_pem is None:
            return {}
        from cryptography.hazmat.primitives import hashes, serialization  # lazy
        from cryptography.hazmat.primitives.asymmetric import padding, rsa

        ts = str(int(time.time() * 1000))
        message = f"{ts}{method}{path}".encode()
        key = serialization.load_pem_private_key(self._private_key_pem, password=None)
        if not isinstance(key, rsa.RSAPrivateKey):
            raise TypeError("Kalshi request signing requires an RSA private key")
        signature = key.sign(
            message,
            padding.PSS(
                mgf=padding.MGF1(hashes.SHA256()),
                salt_length=padding.PSS.DIGEST_LENGTH,
            ),
            hashes.SHA256(),
        )
        return {
            "KALSHI-ACCESS-KEY": self._api_key_id,
            "KALSHI-ACCESS-TIMESTAMP": ts,
            "KALSHI-ACCESS-SIGNATURE": base64.b64encode(signature).decode(),
        }

    def _get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        # The signed path must match the requested URL's path exactly, so it
        # is derived from base_url rather than hardcoded, in case the host
        # carries a different version prefix.
        signed_path = urlsplit(self.base_url).path + path
        url = self.base_url + path
        for attempt in range(self._max_retries + 1):
            if self._request_delay > 0:
                _sleep(self._request_delay)
            # re-sign each attempt so the auth timestamp stays fresh
            headers = self._auth_headers("GET", signed_path)
            resp = self._http().get(url, params=params, headers=headers)
            if resp.status_code == 429 and attempt < self._max_retries:
                _sleep(_retry_wait(resp.headers.get("Retry-After"), attempt))
                continue
            resp.raise_for_status()
            result: dict[str, Any] = resp.json()
            return result
        raise RuntimeError("unreachable: retry loop exhausted without return")

    def exchange_status(self) -> dict[str, Any]:
        return self._get("/exchange/status")

    def historical_cutoff(self) -> dict[str, Any]:
        return self._get("/historical/cutoff")

    def iter_pages(
        self,
        *,
        historical: bool = False,
        status: str | None = None,
        params: dict[str, Any] | None = None,
        page_limit: int = 1000,
    ) -> Iterator[dict[str, Any]]:
        """Yield each raw page response across all cursor pages.

        `historical=True` hits `/historical/markets` for markets older than the
        cutoff. Termination is on a null/absent cursor (the documented
        contract). A `seen` set of cursors additionally breaks any cycle (a
        single echo or a multi-step loop) so a misbehaving server cannot spin
        forever against the rate limit, without truncating a well-behaved pull
        early (each page's markets are yielded before the cursor is inspected).
        """
        path = "/historical/markets" if historical else "/markets"
        query: dict[str, Any] = dict(params or {})
        query["limit"] = page_limit
        if status is not None:
            query["status"] = status
        cursor: str | None = None
        seen: set[str] = set()
        while True:
            if cursor:
                query["cursor"] = cursor
            page = self._get(path, query)
            yield page
            next_cursor = page.get("cursor")
            if not next_cursor or next_cursor in seen:
                break
            seen.add(next_cursor)
            cursor = next_cursor

    def iter_markets(
        self,
        *,
        historical: bool = False,
        status: str | None = None,
        params: dict[str, Any] | None = None,
        page_limit: int = 1000,
    ) -> Iterator[dict[str, Any]]:
        """Yield market objects across all cursor pages (flattens iter_pages)."""
        for page in self.iter_pages(
            historical=historical, status=status, params=params, page_limit=page_limit
        ):
            yield from page.get("markets", [])

    def get_candlesticks(
        self,
        series_ticker: str,
        ticker: str,
        start_ts: int,
        end_ts: int,
        period_interval: int = 60,
        historical: bool = False,
    ) -> dict[str, Any]:
        """Fetch candlesticks for a market (period_interval in {1, 60, 1440}).

        `historical=True` hits `/historical/markets/{ticker}/candlesticks`,
        which has NO series segment, for markets settled before the cutoff.
        This routing is mandatory for the study: the gate window predates the
        cutoff, so every gate-window market's candlesticks (the source of
        `price_as_of`) live only on the historical endpoint. Route on
        `settled_ts` against `GET /historical/cutoff` exactly as the market
        pull does.
        """
        path = candlesticks_path(series_ticker, ticker, historical)
        return self._get(
            path,
            {"start_ts": start_ts, "end_ts": end_ts, "period_interval": period_interval},
        )

    def close(self) -> None:
        if self._client is not None:
            self._client.close()
            self._client = None
