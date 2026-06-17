"""Recover series_ticker and category for every gate-window market (Module 1b).

The series-targeted pull persisted only `event_ticker` on the market rows;
`series_ticker` and `category` are None on every row. Without this join the
category stratum (PRE_REGISTRATION 4) collapses to all-OTHER and the per-series
fee routing (fees.py) falls to the default rule for every market, mispricing the
index and the listed maker-fee series.

Kalshi event tickers are `<SERIES>-<EVENT_SUFFIX>`. MOST series tickers carry no
dash (`SAGAWARDACTR-24` -> `SAGAWARDACTR`; `KXNFLGAME-24SEP08` -> `KXNFLGAME`),
but a minority do (`GAS-MONTH`, `KXNFLWINS-TB`), so a naive first-dash split
mis-derives them. The robust join matches the LONGEST series-map key the event
ticker starts with (key, or key followed by a dash), falling back to the
first-dash prefix only when no key matches. The category comes from a one-call
`GET /series` map (pulled offline by `scripts/enrich_series.py` and committed to
`results/series_category.json`).

Lookahead note: a series' category is a static attribute of the contract that
does not change over its life, and the map is joined on a key present at ingest,
so this enrichment introduces no lookahead.

Design choice (deviates from the design spec, with justification): the derived
prefix is carried as `series_ticker` even when it is absent from the category
map, so fee routing can still recognise a listed fee series (KXINX, the marquee
maker series) if the category map is stale. `matched` records whether the series
was in the category map; the category is OTHER when it was not.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from kalshi_flb.categories import CategoryGroup, to_group
from kalshi_flb.records import ResolvedContract


def series_prefix_from_event(event_ticker: str | None) -> str | None:
    """The first-dash prefix of an event ticker (the fallback series derivation).

    Used only when no series-map key matches (most series have no dash, so the
    first-dash prefix is the series). Returns None for an empty/whitespace event
    ticker. An event ticker with no dash is returned as-is.
    """
    if not event_ticker:
        return None
    stripped = event_ticker.strip()
    if not stripped:
        return None
    return stripped.split("-", 1)[0]


def match_series_key(event_ticker: str, series_map: dict[str, dict[str, str]]) -> str | None:
    """The LONGEST series-map key the event ticker starts with (key or key + '-').

    Tries the event-ticker prefixes at each dash boundary, longest first, so a
    dashed series key (`GAS-MONTH`) is recovered from its event (`GAS-MONTH-24`)
    rather than mis-split to its first dash. Returns None when no key matches.
    """
    parts = event_ticker.split("-")
    for i in range(len(parts), 0, -1):
        candidate = "-".join(parts[:i])
        if candidate in series_map:
            return candidate
    return None


@dataclass(frozen=True)
class SeriesEnrichment:
    """The recovered series ticker and category group for a contract."""

    series_ticker: str | None
    category: CategoryGroup
    matched: bool  # whether the series was found in the committed category map


@dataclass(frozen=True)
class EnrichmentAudit:
    """Coverage of the series/category join over a population."""

    n_total: int
    n_matched: int
    n_unmatched: int
    n_no_event: int

    @property
    def match_rate(self) -> float:
        return self.n_matched / self.n_total if self.n_total else 0.0


def load_series_map(path: Path) -> dict[str, dict[str, str]]:
    """Load the committed series-to-category map (`{series_ticker: {category}}`)."""
    with path.open(encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"series map at {path} is not a JSON object")
    return data


def enrich_contract(
    contract: ResolvedContract, series_map: dict[str, dict[str, str]]
) -> SeriesEnrichment:
    """Map a contract to its (series_ticker, CategoryGroup) via the series map.

    Resolves the series via the longest matching series-map key (so dashed series
    tickers are recovered correctly); the category is looked up there and
    collapsed to a frozen group. When no key matches, the first-dash prefix is
    kept as the series ticker (for fee routing) but maps to OTHER, flagged
    `matched=False`.
    """
    event = contract.event_ticker
    if not event or not event.strip():
        return SeriesEnrichment(series_ticker=None, category=CategoryGroup.OTHER, matched=False)
    key = match_series_key(event.strip(), series_map)
    if key is None:
        fallback = series_prefix_from_event(event)
        return SeriesEnrichment(series_ticker=fallback, category=CategoryGroup.OTHER, matched=False)
    return SeriesEnrichment(
        series_ticker=key,
        category=to_group(series_map[key].get("category")),
        matched=True,
    )


def enrich_population(
    contracts: list[ResolvedContract], series_map: dict[str, dict[str, str]]
) -> tuple[dict[str, SeriesEnrichment], EnrichmentAudit]:
    """Enrich a whole population, keyed by ticker, with a coverage audit."""
    out: dict[str, SeriesEnrichment] = {}
    n_matched = 0
    n_unmatched = 0
    n_no_event = 0
    for c in contracts:
        enr = enrich_contract(c, series_map)
        out[c.ticker] = enr
        if enr.series_ticker is None:
            n_no_event += 1
        elif enr.matched:
            n_matched += 1
        else:
            n_unmatched += 1
    audit = EnrichmentAudit(
        n_total=len(contracts),
        n_matched=n_matched,
        n_unmatched=n_unmatched,
        n_no_event=n_no_event,
    )
    return out, audit
