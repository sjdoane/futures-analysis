"""The three frozen kill-gate criteria and the verdict (Module 5).

Evaluates PRE_REGISTRATION section 9 on the gate window:
1. The net-of-cost favorite-end edge has a ONE-sided 95% lower bound at or below
   zero (the edge is inside the noise net of the cost floor).
2. The net-edge calendar trend is negative AND significant at 5% AND its linear
   projection puts the edge at or below zero within two years.
3. The capacity ceiling is below the 200-contract minimum-viable size.

KILL on ANY criterion. The verdict is driven by the pre-registered PRIMARY
hypothesis (buy-favorite, maker fill, threshold 0.85, the primary horizon H3),
so a single result is reported without selection; the per-(category, horizon)
cells are the stratified detail. An underpowered cell (fewer than two event
clusters, or too few favorite-band observations) is INCONCLUSIVE, never an
auto-kill. A kill is a complete, reportable, success-shaped deliverable.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import timedelta

from kalshi_flb.analysis.capacity import (
    MIN_VIABLE_CONTRACTS,
    CapacityCap,
    CapacitySummary,
    summarize_capacity,
)
from kalshi_flb.analysis.cost import CostedRow
from kalshi_flb.analysis.flb_surface import CalendarTrend, calendar_trend_of_net_edge
from kalshi_flb.calibration.intervals import (
    cluster_bootstrap_mean_lower_bound,
    cluster_robust_mean_lower_bound,
)
from kalshi_flb.categories import CategoryGroup
from kalshi_flb.horizons import HorizonBand, band_for_lead_time

# A cell needs at least this many favorite-band observations and two event
# clusters to be powered enough to evaluate (below this it is inconclusive).
MIN_CELL_OBS = 30
# The calendar-trend SE is meaningless with too few event clusters, so criterion
# 2 is reported as inconclusive (not a kill) below this many clusters.
MIN_TREND_CLUSTERS = 3
# The overall verdict kills if the pre-registered primary kills OR a material
# fraction of the powered per-category cells kill. "Material" is frozen as: at
# least this many powered category cells, with strictly more than half killing
# (PRE_REGISTRATION amendment 2026-06-16).
MIN_MATERIAL_CELLS = 3


@dataclass(frozen=True)
class Criterion1Result:
    net_mean: float
    lower_bound_robust: float
    lower_bound_bootstrap: float
    kill: bool
    agreement: bool
    n_obs: int
    n_clusters: int


@dataclass(frozen=True)
class Criterion2Result:
    trend: CalendarTrend | None
    slope_negative: bool
    significant: bool
    projects_nonpositive_2yr: bool
    kill: bool


@dataclass(frozen=True)
class Criterion3Result:
    summary: CapacitySummary
    median_ceiling: float
    frac_below_min_viable: float
    kill: bool
    depth_deferred: bool = True
    position_limit_deferred: bool = True


@dataclass(frozen=True)
class CellVerdict:
    group: CategoryGroup | None  # None = pooled across categories
    band: HorizonBand
    lead_seconds: int
    threshold: float
    n_favorite_obs: int
    n_favorite_events: int
    criterion1: Criterion1Result | None
    criterion2: Criterion2Result | None
    criterion3: Criterion3Result | None
    underpowered: bool
    kill: bool
    survives: bool  # powered AND no criterion fired


@dataclass(frozen=True)
class GateVerdict:
    headline: CellVerdict
    cells: tuple[CellVerdict, ...]
    n_cells_killed: int
    n_cells_survived: int
    overall: str  # "KILL" | "PROCEED" | "INCONCLUSIVE"
    kill_reasons: tuple[str, ...]
    caveats: tuple[str, ...] = field(default_factory=tuple)


def _favorite(costed: Sequence[CostedRow], threshold: float) -> list[CostedRow]:
    # "Favorites priced at or above" the threshold (PRE_REGISTRATION sections
    # 5/9): inclusive, so a 0.85-priced favorite is in the 0.85 band.
    return [c for c in costed if c.row.price >= threshold]


def evaluate_criterion_1(
    favorite: Sequence[CostedRow], *, n_bootstrap: int = 10000, seed: int = 0
) -> Criterion1Result | None:
    """Criterion 1: the one-sided 95% lower bound on the net edge <= 0 kills.

    Uses `cluster_robust_mean_lower_bound` (the one-sided z = 1.645, clustered on
    event) as the primary bound and `cluster_bootstrap_mean_lower_bound` as the
    agreement cross-check. Returns None when there are fewer than two events.
    """
    values = [float(c.net_return_per_dollar) for c in favorite]
    events = [c.row.event_ticker for c in favorite]
    if len(set(events)) < 2 or len(values) < 2:
        return None
    net_mean = sum(values) / len(values)
    lb_robust = cluster_robust_mean_lower_bound(values, events, 0.95)
    lb_boot = cluster_bootstrap_mean_lower_bound(
        values, events, one_sided_confidence=0.95, n_resamples=n_bootstrap, seed=seed
    )
    return Criterion1Result(
        net_mean=net_mean,
        lower_bound_robust=lb_robust,
        lower_bound_bootstrap=lb_boot,
        kill=lb_robust <= 0.0,
        agreement=(lb_robust <= 0.0) == (lb_boot <= 0.0),
        n_obs=len(values),
        n_clusters=len(set(events)),
    )


def evaluate_criterion_2(favorite: Sequence[CostedRow]) -> Criterion2Result | None:
    """Criterion 2: negative AND significant AND projects-nonpositive net-edge trend.

    Returns None when the trend cannot be estimated (too few observations,
    clusters, or no calendar spread).
    """
    try:
        trend = calendar_trend_of_net_edge(favorite)
    except (ValueError, ZeroDivisionError):
        return None
    if trend.n_clusters < MIN_TREND_CLUSTERS:
        # Too few event clusters for a meaningful clustered slope test; the trend
        # is inconclusive rather than a kill.
        return None
    slope_neg = trend.slope < 0.0
    significant = trend.p_value < 0.05
    projects_nonpos = trend.projected_value <= 0.0
    return Criterion2Result(
        trend=trend,
        slope_negative=slope_neg,
        significant=significant,
        projects_nonpositive_2yr=projects_nonpos,
        kill=slope_neg and significant and projects_nonpos,
    )


def evaluate_criterion_3(
    favorite: Sequence[CostedRow], caps_by_ticker: dict[str, CapacityCap]
) -> Criterion3Result | None:
    """Criterion 3: the volume-proxy capacity ceiling below 200 contracts kills.

    The verdict is on the favorite-band markets' median ceiling; a kill is robust
    (the true ceiling is at most the volume proxy), a pass is provisional (depth
    and the position limit are deferred). Returns None when no favorite-band
    market has a capacity cap.
    """
    tickers = {c.row.ticker for c in favorite}
    caps = [caps_by_ticker[t] for t in tickers if t in caps_by_ticker]
    if not caps:
        return None
    summary = summarize_capacity(caps)
    return Criterion3Result(
        summary=summary,
        median_ceiling=summary.median_ceiling,
        frac_below_min_viable=summary.frac_below_min_viable,
        kill=summary.median_ceiling < MIN_VIABLE_CONTRACTS,
    )


def evaluate_cell(
    costed: Sequence[CostedRow],
    caps_by_ticker: dict[str, CapacityCap],
    *,
    group: CategoryGroup | None,
    band: HorizonBand,
    lead_seconds: int,
    threshold: float,
    n_bootstrap: int = 10000,
    seed: int = 0,
) -> CellVerdict:
    """Evaluate the three criteria for one cell at one threshold."""
    favorite = _favorite(costed, threshold)
    n_obs = len(favorite)
    n_events = len({c.row.event_ticker for c in favorite})
    underpowered = n_obs < MIN_CELL_OBS or n_events < 2

    c1 = (
        None if underpowered
        else evaluate_criterion_1(favorite, n_bootstrap=n_bootstrap, seed=seed)
    )
    c2 = None if underpowered else evaluate_criterion_2(favorite)
    c3 = None if underpowered else evaluate_criterion_3(favorite, caps_by_ticker)

    fired = [c.kill for c in (c1, c2, c3) if c is not None]
    kill = bool(fired) and any(fired) and not underpowered
    survives = (not underpowered) and bool(fired) and not any(fired)
    return CellVerdict(
        group=group,
        band=band,
        lead_seconds=lead_seconds,
        threshold=threshold,
        n_favorite_obs=n_obs,
        n_favorite_events=n_events,
        criterion1=c1,
        criterion2=c2,
        criterion3=c3,
        underpowered=underpowered,
        kill=kill,
        survives=survives,
    )


def evaluate_gate(
    costed_by_lead: dict[int, list[CostedRow]],
    caps_by_ticker: dict[str, CapacityCap],
    *,
    primary_threshold: float = 0.85,
    primary_lead_seconds: int = 259200,  # 3 days (H3)
    n_bootstrap: int = 10000,
    seed: int = 0,
    caveats: Sequence[str] = (),
) -> GateVerdict:
    """Evaluate the gate: the pooled H3 headline plus per-category and per-lead cells.

    The overall verdict is KILL if the pre-registered primary (the pooled headline
    at H3, threshold 0.85) kills OR if a material fraction of the powered
    per-category cells kill (at least MIN_MATERIAL_CELLS powered, strictly more
    than half killing; PRE_REGISTRATION amendment 2026-06-16); PROCEED if the
    headline survives and the strata do not materially kill; INCONCLUSIVE if the
    headline is underpowered. The per-category cells (at the primary lead) and the
    pooled per-lead cells (the horizon view, excluding the primary lead so it is
    not double-counted with the headline) are the disjoint stratified detail.
    """
    primary = costed_by_lead.get(primary_lead_seconds, [])
    primary_band = _band_for_lead(primary_lead_seconds)
    headline = evaluate_cell(
        primary, caps_by_ticker, group=None, band=primary_band,
        lead_seconds=primary_lead_seconds, threshold=primary_threshold,
        n_bootstrap=n_bootstrap, seed=seed,
    )

    # Per-category cells at the primary lead (the disjoint category stratification).
    category_cells: list[CellVerdict] = []
    by_cat: dict[CategoryGroup, list[CostedRow]] = {}
    for c in primary:
        by_cat.setdefault(c.row.group, []).append(c)
    for group in sorted(by_cat, key=lambda g: g.value):
        category_cells.append(evaluate_cell(
            by_cat[group], caps_by_ticker, group=group, band=primary_band,
            lead_seconds=primary_lead_seconds, threshold=primary_threshold,
            n_bootstrap=n_bootstrap, seed=seed,
        ))
    # Pooled cells at every NON-primary lead (the horizon view; the primary lead
    # is the headline and is not re-counted here).
    horizon_cells: list[CellVerdict] = []
    for lead_seconds in sorted(costed_by_lead):
        if lead_seconds == primary_lead_seconds:
            continue
        horizon_cells.append(evaluate_cell(
            costed_by_lead[lead_seconds], caps_by_ticker, group=None,
            band=_band_for_lead(lead_seconds), lead_seconds=lead_seconds,
            threshold=primary_threshold, n_bootstrap=n_bootstrap, seed=seed,
        ))
    cells = [*category_cells, *horizon_cells]

    powered = [c for c in cells if not c.underpowered]
    n_killed = sum(1 for c in powered if c.kill)
    n_survived = sum(1 for c in powered if c.survives)

    # The material-fraction trigger is evaluated over the powered category cells.
    powered_cat = [c for c in category_cells if not c.underpowered]
    n_killed_cat = sum(1 for c in powered_cat if c.kill)
    material_kill = (
        len(powered_cat) >= MIN_MATERIAL_CELLS
        and n_killed_cat * 2 > len(powered_cat)
    )

    if headline.underpowered:
        overall = "INCONCLUSIVE"
    elif headline.kill or material_kill:
        overall = "KILL"
    else:
        overall = "PROCEED"

    reasons: list[str] = []
    if headline.criterion1 is not None and headline.criterion1.kill:
        reasons.append(
            f"criterion 1: net-edge one-sided 95% lower bound "
            f"{headline.criterion1.lower_bound_robust:.4f} <= 0"
        )
    if headline.criterion2 is not None and headline.criterion2.kill:
        reasons.append(
            "criterion 2: net-edge trend negative, significant, projects <= 0 in 2yr"
        )
    if headline.criterion3 is not None and headline.criterion3.kill:
        reasons.append(
            f"criterion 3: median capacity ceiling "
            f"{headline.criterion3.median_ceiling:.0f} < {MIN_VIABLE_CONTRACTS} contracts"
        )
    if material_kill and not headline.kill:
        reasons.append(
            f"material fraction: {n_killed_cat}/{len(powered_cat)} powered category "
            f"cells kill (headline survived but the strata do not)"
        )

    return GateVerdict(
        headline=headline,
        cells=tuple(cells),
        n_cells_killed=n_killed,
        n_cells_survived=n_survived,
        overall=overall,
        kill_reasons=tuple(reasons),
        caveats=tuple(caveats),
    )


def _band_for_lead(lead_seconds: int) -> HorizonBand:
    return band_for_lead_time(timedelta(seconds=lead_seconds))
