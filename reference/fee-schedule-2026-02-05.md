# Kalshi fee schedule (effective Feb 5, 2026)

This is the authoritative, dated record of the Kalshi trading fee schedule used
by the cost model. It is transcribed from the official fee-schedule PDF
([`kalshi-fee-schedule-2026-02-05.pdf`](kalshi-fee-schedule-2026-02-05.pdf),
"Last updated and effective: Feb 5, 2026") and the live per-series fee table at
https://kalshi.com/fee-schedule (captured 2026-06-15, "88 total series", "No
upcoming fee changes scheduled"). The structured form is encoded in
`src/kalshi_flb/fee_schedule.py`; this document is the provenance and the
human-readable source of truth.

## The formula (verbatim from the PDF)

Trading (taker) fee, general markets:

```
fees = round_up(0.07 * C * P * (1 - P))
  P = the price of a contract in dollars (50 cents is 0.5)
  C = the number of contracts being traded
  round up = rounds to the next cent
```

Maker fee:

```
fees = round_up(0.0175 * C * P * (1 - P))   (same P, C, round-up)
```

S&P 500 (INX) and Nasdaq-100 (NASDAQ100) markets:

```
fees = round_up(0.035 * C * P * (1 - P))    (taker)
```

## The load-bearing structural facts

1. The taker (general trading) fee applies to ALL markets except the specific
   products listed below.
2. Maker fees are charged ONLY for series included in the "Maker Fees" section.
   For every other market, a resting (maker) order that executes is NOT charged
   a fee. In other words: maker fees are the exception, not the rule. Most
   markets (the long tail) have a FREE maker side.
3. The fee is per fill and rounds UP to the next cent, so the per-contract fee
   peaks at P = 0.50 and is small at the price extremes where the FLB is largest.
4. S&P/Nasdaq series (ticker begins with INX or NASDAQ100) use the 0.035 taker
   coefficient; the PDF states "any other market beginning with the INX [or
   NASDAQ100] ticker", so these match by ticker PREFIX.
5. A maker-fee rounding reimbursement applies if monthly excess exceeds $10
   (not modeled per trade).
6. No settlement fee, no membership fee, ACH deposits/withdrawals free, debit
   deposits up to 2 percent (none of these enter the per-trade cost model).

## Implication for this study

The exploitable favorite-longshot edge sits on the favorite end as a maker. The
maker fee is therefore the load-bearing cost, and it is ZERO on the long tail
(standard markets) and 0.0175 only on the ~70 listed marquee series. This sets
up the central tension the report must price: the long-tail markets, where the
FLB is largest and the maker side is fee-free, are also the thinnest (lowest
capacity); the marquee series have a maker fee but more liquidity.

## Per-series fee table (live page, captured 2026-06-15)

Multiplier 1 means the 0.07 taker / 0.0175 maker coefficients; multiplier 0.5
means 0.035 taker. "Maker" = the series additionally charges the maker fee;
"taker only" = resting orders are free; "no fees" = neither side is charged.

### Standard (default, any series not listed below)
- Taker 0.07, maker 0.00 (FREE). Fee range per 100 contracts: taker $0.07 to $1.75.

### Maker-fee series (multiplier 1: taker 0.07, maker 0.0175)
KXAAAGASM, KXATPMATCH, KXBALLONDOR, KXBTCMAX150, KXCPI, KXCPIYOY, KXEGGS,
KXEMMYCACTO, KXEMMYCACTR, KXEMMYCSERIES, KXEMMYDACTO, KXEMMYDACTR, KXEMMYDSERIES,
KXFED, KXFEDDECISION, KXGDP, KXHEISMAN, KXIPO, KXLALIGA, KXLLM1, KXMARMAD,
KXMENWORLDCUP, KXMLB, KXMLBAL, KXMLBASGAME, KXMLBGAME, KXMLBNL, KXNASCARRACE,
KXNBA, KXNBAMVP, KXNCAAF, KXNCAAFACC, KXNCAAFB10, KXNCAAFB12, KXNCAAFGAME,
KXNCAAFPLAYOFF, KXNCAAFSEC, KXNFLAFCCHAMP, KXNFLAFCEAST, KXNFLAFCNORTH,
KXNFLAFCSOUTH, KXNFLAFCWEST, KXNFLCOTY, KXNFLCPOTY, KXNFLDPOTY, KXNFLDROTY,
KXNFLGAME, KXNFLMVP, KXNFLNFCCHAMP, KXNFLNFCEAST, KXNFLNFCNORTH, KXNFLNFCSOUTH,
KXNFLNFCWEST, KXNFLOPOTY, KXNFLOROTY, KXNHL, KXPAYROLLS, KXPGARYDER, KXPGASOLHEIM,
KXPGATOUR, KXRATECUTCOUNT, KXSB, KXSUPERBOWLHEADLINE, KXU3, KXUCL, KXWCGAME,
KXWNBA, KXWNBAGAME, KXWTAMATCH

### Index series, taker only (multiplier 0.5: taker 0.035, maker free)
KXINX, KXINXMAXY, KXINXMINY, KXINXPOS, KXINXU, KXNASDAQ100, KXNASDAQ100U
(and, per the PDF, any other market whose ticker begins with INX or NASDAQ100)

### Index series with maker fee (multiplier 0.5: taker 0.035, maker 0.00875)
KXINXY, KXNASDAQ100Y

### No-fee series (taker 0, maker 0)
KXBTCY, KXCITRINI, KXDOED, KXELECTIRAN, KXETHY, KXGAMBLINGREPEAL, KXGREENLAND,
KXIRANDEMOCRACY, KXLAYOFFSYINFO, KXPAHLAVIHEAD

## Refresh procedure

The live per-series roster changes (Kalshi adds and removes maker-fee and no-fee
series). To refresh: re-read https://kalshi.com/fee-schedule and the linked PDF,
update `src/kalshi_flb/fee_schedule.py` and this document with the new effective
date, and record the change in CHANGELOG. The effective date is stamped in the
module so a result can be traced to the schedule it was computed against.
