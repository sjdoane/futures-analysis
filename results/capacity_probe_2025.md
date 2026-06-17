# Capacity probe: is the gate's capacity kill regime-specific?

Post-gate exploratory analysis (2026-06-16). The Phase 2 kill gate fired on
criterion 3 (capacity): on the 2023-2024 gate window the favorite-maker FLB edge
is real and net-positive (one-sided 95 percent lower bound +2.19 percent, not
decaying) but the median favorite market absorbs only about 6 contracts, far
below the 200-contract minimum-viable size. Capacity is the binding constraint,
and capacity is the dimension that differs most between the thin early-Kalshi
gate window and the deeper current market. This note asks whether that constraint
also binds on the 2025-2026 markets.

## The discipline: strictly outcome-blind

The 2025-2026 window is RESERVED for the Phase 4 walk-forward validation; its
value is staying untouched until the formal out-of-sample test. This probe does
not violate that reserve because it is OUTCOME-BLIND: it measures only market
microstructure (the entry quote price and the traded volume) and NEVER reads a
resolution, computes a calibration, or fits a strategy parameter. Market depth
and the existence of a favorite quote are structural facts knowable without any
outcome, so measuring them does not consume the validation window's predictive
information. The FLB EDGE on 2025-2026 (price versus realized YES, and the
strategy return) remains unmeasured and reserved.

Reproduce with `scripts/probe_capacity_2025.py` (overall, from the markets
snapshot) and `scripts/probe_favorite_capacity.py` (favorite band, from a
`scripts/pull_candlesticks.py --min-settled 2025-01-01 --max-settled 2026-01-01
--sample 20000 --seed 0` candle pull).

## Overall market depth (volume-participation ceiling, 0.10 * ADV, contracts)

| Window | median | p90 | percent >= 200 |
|---|---|---|---|
| Gate 2023-2024 (all traded) | 26.7 | 336 | 14.2 |
| Validation 2025-2026 (all traded) | 60.8 | 2,486 | 33.5 |

By category, 2025-2026 vs gate: Sports exploded from 4 markets to 769,147
(median ceiling 101, 40 percent viable); Weather median 57 to 187 (49 percent
viable); every category deeper. The overall market is 2 to 3 times deeper.

## Favorite-band depth (price >= 0.85 at the 3-day lead), the gate's actual band

A 20,000-market random sample of 2025 traded markets (19,784 pulled, 16,711 with
candles) yielded 382 favorites at the 3-day entry lead (favorite rate 2.3
percent; lower than the gate's 6 percent because 2025 is Sports-dominated and a
game three days out is rarely a >= 0.85 favorite). Median favorite entry price
0.975.

| | Gate favorites | 2025 favorites |
|---|---|---|
| median ceiling | ~6.3 | 15.2 |
| p25 / p75 / p90 | -- | 0.8 / 99.4 / 505 |
| percent >= 50 | -- | 33.8 |
| percent >= 200 | ~5 (median 6.3 implies few) | 18.3 |

## Reading and caveats

- The capacity kill is PARTIALLY regime-specific. 2025 favorites are about 2.4
  times deeper than gate-window favorites, but the MEDIAN 2025 favorite still
  absorbs only about 15 contracts, far below 200. The broad uniform strategy is
  capacity-bound in BOTH regimes, so the pre-registered gate kill holds.
- There is a real but NARROW viable corner: about 18 percent of 2025 favorites
  individually clear the 200-contract bar (p90 about 505). A capacity-managed
  strategy confined to the deepest favorites would clear the minimum-viable size.
- The 18 percent is an UNDERSTATEMENT: Crypto and Financials, likely the deepest
  categories, were excluded at the markets pull and are absent here.
- The median favorite price is 0.975, so this is an extreme-favorite trade with a
  high (1-p) capital base: the per-dollar return is strong (the gate's +2.78
  percent net over a roughly three-day hold) but the absolute dollar size per
  market is small.
- The 2025-2026 EDGE is unmeasured (reserved). This probe establishes capacity,
  not that the FLB holds out-of-sample.
- The favorite sample is modest (n = 382), so the 18.3 percent and the 15.2
  median carry sampling uncertainty (a fraction standard error of about 2 points);
  the direction is robust, the second decimal is not.

## Conclusion

The favorite-longshot bias on Kalshi is real and net-positive as a maker, and it
is capacity-bound below an investable size for the broad strategy in both the
gate window and the current market. A capacity-managed strategy on the deepest
favorites (and the excluded Crypto and Financials) is a genuine but narrow corner
whose out-of-sample edge would have to be established by the Phase 4 validation,
not by this outcome-blind capacity probe.
