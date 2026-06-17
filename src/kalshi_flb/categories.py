"""Map the raw Kalshi `category` string to the frozen study category groups.

The study stratifies by category (PRE_REGISTRATION.md section 4). The raw
category field on the series/event objects uses Kalshi's own labels
(observed: Economics, Politics, Sports, Entertainment, Financials); this
module collapses them to the seven frozen groups so the stratification is
stable even as Kalshi adds or renames raw categories. Unknown raw labels
map to OTHER and are logged by the caller so the mapping can be extended
deliberately rather than silently misfiled.
"""

from __future__ import annotations

from enum import Enum


class CategoryGroup(Enum):
    POLITICS = "Politics"
    ECONOMICS = "Economics"
    FINANCIALS = "Financials"
    CRYPTO = "Crypto"
    SPORTS = "Sports"
    WEATHER = "Weather"
    ENTERTAINMENT = "Entertainment"
    OTHER = "Other"


# Raw label (lowercased) to group. Extend deliberately; do not guess.
# Crypto is kept distinct from Financials because METHODOLOGY section 8 treats
# crypto as its own category-dependence decay axis; folding it into Financials
# would erase that signal.
#
# FROZEN against the live category pull (2026-06-16, GET /series, 10882 series;
# PRE_REGISTRATION section 4 "the raw label set is confirmed against a live
# category pull before Phase 2"). The 18 live raw labels and their deliberate
# group assignments:
#   Politics, Elections, World          -> POLITICS  (World = geopolitics)
#   Economics                           -> ECONOMICS
#   Financials, Commodities, Companies  -> FINANCIALS (financial-market events)
#   Crypto                              -> CRYPTO
#   Sports                              -> SPORTS
#   Climate and Weather                 -> WEATHER
#   Entertainment                       -> ENTERTAINMENT
#   Science and Technology, Health, Education, Exotics, Mentions, Social,
#     Transportation                    -> OTHER
# Commodities/Companies -> FINANCIALS and World -> POLITICS are the only
# judgment calls and are reported as such in the gate artifact; everything else
# is a direct label match. The legacy speculative labels (economy, financial,
# climate, culture) are retained so an older pull still maps.
_RAW_TO_GROUP: dict[str, CategoryGroup] = {
    "politics": CategoryGroup.POLITICS,
    "elections": CategoryGroup.POLITICS,
    "world": CategoryGroup.POLITICS,
    "economics": CategoryGroup.ECONOMICS,
    "economy": CategoryGroup.ECONOMICS,
    "financials": CategoryGroup.FINANCIALS,
    "financial": CategoryGroup.FINANCIALS,
    "commodities": CategoryGroup.FINANCIALS,
    "companies": CategoryGroup.FINANCIALS,
    "crypto": CategoryGroup.CRYPTO,
    "sports": CategoryGroup.SPORTS,
    "weather": CategoryGroup.WEATHER,
    "climate": CategoryGroup.WEATHER,
    "climate and weather": CategoryGroup.WEATHER,
    "entertainment": CategoryGroup.ENTERTAINMENT,
    "culture": CategoryGroup.ENTERTAINMENT,
    "science and technology": CategoryGroup.OTHER,
    "health": CategoryGroup.OTHER,
    "education": CategoryGroup.OTHER,
    "exotics": CategoryGroup.OTHER,
    "mentions": CategoryGroup.OTHER,
    "social": CategoryGroup.OTHER,
    "transportation": CategoryGroup.OTHER,
}


def to_group(raw_category: str | None) -> CategoryGroup:
    """Map a raw category label to a frozen group; OTHER if unknown or null."""
    if raw_category is None:
        return CategoryGroup.OTHER
    return _RAW_TO_GROUP.get(raw_category.strip().lower(), CategoryGroup.OTHER)


def is_known(raw_category: str | None) -> bool:
    """Whether the raw label is in the explicit mapping (not an OTHER fallback)."""
    if raw_category is None:
        return False
    return raw_category.strip().lower() in _RAW_TO_GROUP
