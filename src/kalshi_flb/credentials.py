"""Load Kalshi API credentials from the gitignored study .env.

The credentials raise the API rate tier for the read-only market-data pull
(the anonymous tier rate-limits multi-page pulls). They are used ONLY to sign
GET market-data requests; this study never places an order or touches any
portfolio-write endpoint. The values are never logged.

The .env carries `KALSHI_API_KEY_ID` and `KALSHI_PRIVATE_KEY_PATH` (a path to
the RSA private-key PEM), matching the client's RSA-PSS signing.
"""

from __future__ import annotations

import os
from pathlib import Path

from .client import KalshiClient

_DEFAULT_ENV = Path(__file__).resolve().parents[2] / ".env"


def _parse_env(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        out[key.strip()] = value.strip().strip('"').strip("'")
    return out


def load_kalshi_credentials(
    env_path: Path | None = None,
) -> tuple[str | None, bytes | None]:
    """Return (api_key_id, private_key_pem) from the study .env or environment.

    Returns (None, None) when not configured, so the caller falls back to the
    anonymous tier. The private key is read from the PEM file at
    `KALSHI_PRIVATE_KEY_PATH`. Never logs the values.
    """
    env: dict[str, str] = {}
    path = env_path or _DEFAULT_ENV
    if path.exists():
        env = _parse_env(path)
    key_id = env.get("KALSHI_API_KEY_ID") or os.environ.get("KALSHI_API_KEY_ID")
    pem_path = env.get("KALSHI_PRIVATE_KEY_PATH") or os.environ.get(
        "KALSHI_PRIVATE_KEY_PATH"
    )
    pem: bytes | None = None
    if pem_path and Path(pem_path).exists():
        pem = Path(pem_path).read_bytes()
    return (key_id or None), pem


def make_client(
    env_path: Path | None = None, request_delay: float = 0.0
) -> KalshiClient:
    """Build a KalshiClient, authenticated if credentials are present.

    `request_delay` throttles requests to leave rate-limit headroom for the
    live trading bot that shares the key.
    """
    key_id, pem = load_kalshi_credentials(env_path)
    return KalshiClient(
        api_key_id=key_id, private_key_pem=pem, request_delay=request_delay
    )
