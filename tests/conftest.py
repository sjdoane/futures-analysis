"""Test fixtures and path setup.

Adds the package `src` to the path so the suite runs without an editable
install, and loads the committed sample market payloads.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

_SRC = Path(__file__).resolve().parents[1] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

_FIXTURES = Path(__file__).resolve().parent / "fixtures"


@pytest.fixture
def market_payloads() -> list[dict[str, Any]]:
    """The committed sample market payloads (one per fixture entry)."""
    data = json.loads((_FIXTURES / "markets_sample.json").read_text(encoding="utf-8"))
    markets: list[dict[str, Any]] = data["markets"]
    return markets


@pytest.fixture
def payload_by_ticker(market_payloads: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {m["ticker"]: m for m in market_payloads}
