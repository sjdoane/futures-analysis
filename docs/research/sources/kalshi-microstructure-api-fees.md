# Kalshi Data Model, Microstructure, Fees, and API

> Source note for the Kalshi FLB methodology. Research date: 2026-06-15.
> Scope: documentation supporting a study that ingests resolved Kalshi event contracts at scale and models realistic transaction costs. Fees, limits, and partition windows change; staleness flags are inline.
> Source tiering: OFFICIAL = kalshi.com, docs.kalshi.com, help.kalshi.com, CFTC filings. THIRD-PARTY = everything else, used only for corroboration.

---

## 1. Contract mechanics

- Kalshi lists binary event contracts. Each has a YES side and a NO side. A correct prediction settles at 100 cents ($1.00); incorrect settles at $0. YES and NO are complementary: a YES buyer at price p and a NO buyer at price (1 - p) together fund exactly $1.00. [OFFICIAL: help.kalshi.com "How are prices determined?"]
- Price is quoted in whole cents. Tradeable prices run 1 to 99 cents. Minimum tick is 1 cent. [OFFICIAL help center; the integer-cent pricing is consistent across API objects. Treat the exact "1 cent tick" wording as inferred-but-consistent rather than directly quoted.]
- Price maps directly to implied probability: a YES price of p cents implies a market-estimated p percent probability. [OFFICIAL: news.kalshi.com "how to read probabilities"]
- Multi-outcome events are a group of binary markets under one event, with an event-level flag `mutually_exclusive`. When true, only one market in the event can resolve YES. Each outcome is still its own binary YES/NO market. [OFFICIAL: docs.kalshi.com GetEvents reference]
- The API also exposes scalar/range markets: `market_type` (binary vs scalar), `strike_type`, `floor_strike`, `cap_strike`, `expiration_value`. For a binary-contract study, filter scalar markets out via `market_type`. [OFFICIAL: docs.kalshi.com GetMarkets reference]

---

## 2. Taxonomy and contract lifecycle

### Taxonomy (three-level hierarchy)
- **Series** groups related events; `series_ticker`. Endpoints `GET /series/{series_ticker}`, `GET /series`.
- **Event** belongs to one series, contains one or more markets; carries `event_ticker`, `title`, `sub_title`, `mutually_exclusive`, and (when requested) a nested `markets` array. `GET /events`, `GET /events/{event_ticker}`. Multivariate events served via `GET /events/multivariate`.
- **Market** is the tradeable binary contract; `ticker`, `event_ticker`. `GET /markets`, `GET /markets/{ticker}`.
[OFFICIAL: docs.kalshi.com docs index https://docs.kalshi.com/llms.txt and the individual reference pages]

### Lifecycle / status values
From the official Market Lifecycle doc (https://docs.kalshi.com/getting_started/market_lifecycle):

| status | meaning |
|---|---|
| `initialized` | created, not yet open |
| `active` | open for trading |
| `inactive` | temporarily deactivated; trading paused, not closed |
| `closed` | past `close_time`; no new orders; awaiting determination |
| `determined` | result known; settlement timer running |
| `disputed` | result challenged; may be re-determined |
| `amended` | re-determined after dispute; settlement timer restarts |
| `finalized` | settlement complete, positions paid; terminal state |

Consistency flag: the GetMarkets `status` query-filter enum is documented as `unopened, open, paused, closed, settled`, while the lifecycle prose uses `initialized/active/inactive/.../finalized`. The filter vocabulary and object-state vocabulary differ. For pulling resolved contracts, use the timestamp filters plus `result`, and verify the live enum against `GET /markets` before a bulk pull rather than assuming the literal string `settled` equals the object's `finalized`.

### Close-to-settlement timing (critical for lookahead control)
- Trading stops at `close_time` (status `closed`). The outcome becomes known (`determined`), at which point a settlement timer runs for `settlement_timer_seconds`. On completion (`finalized`) positions pay out. [OFFICIAL lifecycle doc]
- Determination latency is data-source-dependent: roughly one hour to more than twelve hours after close, with settlement typically a few hours after determination and occasionally longer. The rulebook states the Settlement Date shall be no later than the day after the Expiration Date unless the outcome is under review. [OFFICIAL rulebook language; latency ranges corroborated THIRD-PARTY]
- Implication for lookahead: there is a real, variable gap (hours, occasionally over a day) between `close_time` and the moment `result` is final. Any feature computed at or after close must respect `close_time` for tradeability and `settlement_ts` for outcome-knowledge.

### Outcome and settlement fields
- Resolution outcome: `result`, values `yes` / `no` / `scalar` / `void` (void = cancelled, no payout). [OFFICIAL]
- Settlement timestamp: `settlement_ts` (populated once settlement completes). Related timing fields: `close_time`, `open_time`, `expected_expiration_time`, `latest_expiration_time`, `settlement_timer_seconds`. Settlement value in `settlement_value_dollars`. [OFFICIAL: get-markets.md]

---

## 3. Fee schedule (current as of 2026): the load-bearing section

Official location: the fee schedule is published as a PDF linked from the site footer and the help center (https://kalshi.com/docs/kalshi-fee-schedule.pdf, also https://kalshi.com/fee-schedule and https://help.kalshi.com/trading/fees). The help center states the complete fee schedule and the math behind the fees are posted at the bottom of the website. [OFFICIAL]

VERIFICATION STATUS: CONFIRMED from the official fee PDF (effective Feb 5, 2026), supplied by the project owner and committed at `reference/kalshi-fee-schedule-2026-02-05.pdf`. The structured schedule and the full per-series roster are in `reference/fee-schedule-2026-02-05.md` and encoded in `src/kalshi_flb/fee_schedule.py`. The one correction the official PDF forced on the earlier corroborated reading: the maker fee is charged ONLY on the series listed in the Maker Fees section; all other markets have a free maker side. The general formula below is verbatim from the PDF.

### General formula (current 2026 schedule)
Taker (general markets):
```
fees = round_up_to_cent( 0.07 * C * P * (1 - P) )
```
Maker (general markets):
```
fees = round_up_to_cent( 0.0175 * C * P * (1 - P) )
```
where `C` = number of contracts and `P` = price in dollars (50 cents -> 0.50). The maker coefficient (0.0175) is one quarter of the taker coefficient (0.07). [OFFICIAL formula per help-center pointer; coefficients corroborated by multiple THIRD-PARTY 2026 guides: pm.wiki, marketmath.io, predictionhunt.com, whirligigbear.substack.com]

### Rounding rule
Round UP to the next whole cent, per fill. The fee is computed and rounded per execution, not per order; partial fills each round up independently. This is the dominant cost driver for small fills: a single contract almost always rounds up to 1 cent regardless of price.

### Special-coefficient markets
S&P 500 (INX) and NASDAQ-100 (NASDAQ100) markets use HALF the general taker coefficient:
```
fees = round_up_to_cent( 0.035 * C * P * (1 - P) )   [INX and NASDAQ100 taker]
```
STALENESS FLAG: the roster of special-coefficient series changes over time (Kalshi has toggled discounted or zero coefficients on financial/crypto/sports series and run promotional zero-fee series). Do not hardcode the special-market list; pull it from the current PDF at study time and store the dated coefficient table as a versioned artifact.

### Maker rebate
No maker rebate. Makers pay a positive fee (the 0.0175 formula), only when their resting order executes; resting/cancelled orders incur no fee. [OFFICIAL: help.kalshi.com fees page on the no-cancel-fee point]

### Deposit / withdrawal / settlement / membership fees
No settlement or membership fee. ACH deposits free. Debit-card and wire deposits and some withdrawals may carry a fee. The exact funding-fee numbers were not confirmed from an official page in this pass and do not enter a per-trade cost model.

### Worked fee examples
Single contract (C = 1), general taker 0.07, round up to next cent:

| P | 0.07 * P * (1-P) | exact | rounded up |
|---|---|---|---|
| 0.05 | 0.07 * 0.05 * 0.95 | $0.003325 | $0.01 |
| 0.50 | 0.07 * 0.50 * 0.50 | $0.0175 | $0.02 |
| 0.95 | 0.07 * 0.95 * 0.05 | $0.003325 | $0.01 |

100 contracts (C = 100), general taker, one round-up on the aggregate:

| P | 0.07 * 100 * P * (1-P) | exact | rounded up |
|---|---|---|---|
| 0.05 | 0.07 * 100 * 0.0475 | $0.3325 | $0.34 |
| 0.50 | 0.07 * 100 * 0.25 | $1.75 | $1.75 |
| 0.95 | 0.07 * 100 * 0.0475 | $0.3325 | $0.34 |

Maker equivalents are one quarter of the pre-rounding number; INX/NASDAQ100 taker is half.

Modeling note (per-fill rounding bites): because round-up is per fill, a 100-lot filling in ten 10-lots at P=0.05 pays 10 * round_up(0.07 * 10 * 0.0475) = 10 * round_up($0.03325) = 10 * $0.04 = $0.40, not $0.34. The cost model must take a fill-count assumption, not just a notional.

---

## 4. Microstructure

- Order types: limit orders and "quick orders" (market / immediate marketable orders). A limit order resting unmatched becomes a resting order in the central limit order book. [OFFICIAL: help.kalshi.com order types]
- Maker vs taker: a quick order or a marketable limit order that executes immediately takes liquidity (taker fee); an order that rests and is later hit provides liquidity (lower maker fee). Resting and cancelled orders pay nothing.
- Tick size: 1 cent; prices are whole-cent integers 1 to 99.
- Bid-ask spreads: not published as a fixed number. Empirically tight (1 to a few cents) on high-volume series and wide (5 to 20-plus cents) or one-sided on thin/long-tail markets. Derive spreads empirically from the orderbook / candlestick `yes_bid`/`yes_ask` fields rather than assuming. [THIRD-PARTY qualitative]
- Liquidity by category: highly uneven. A large fraction of listed markets are thin or never-traded long-tail contracts; volume concentrates in a small number of marquee series. A first-order selection concern (section 6).
- Volume / open interest: exposed per market as `volume_fp`, `volume_24h_fp`, `open_interest_fp`, `liquidity_dollars`. Ranges span zero to millions of contracts; summarize from the pulled sample rather than quoting a figure.
- Position limits / capacity: governed by Kalshi's CFTC-filed rulebook. Reported figures include a per-contract position limit of 25,000 contracts for certain $1 contracts, with much higher ECP caps, and a distinction between a hard Position Limit and a Position Accountability Level that triggers enhanced review. STALENESS FLAG: limits are per-series and amended frequently (the 25,000 figure is contract-class-specific, not universal); read the per-series limit from the current rulebook/contract terms, not a global constant. [OFFICIAL: CFTC rulebook filings]

---

## 5. Public REST API (Trade API v2)

- Base URLs (OFFICIAL, https://docs.kalshi.com/getting_started/quick_start_authenticated_requests):
  - Production (per docs): `https://api.kalshi.com/trade-api/v2`. CORRECTION (verified 2026-06-15): `api.kalshi.com` does NOT resolve via DNS from the development machine; the live v2 API is reachable at `https://api.elections.kalshi.com/trade-api/v2` (the legacy host, which serves all categories, not only elections). `trading-api.kalshi.com` resolves but returns 401 on the status endpoint. The data layer uses `api.elections.kalshi.com` as the base, configurable.
  - Demo: `https://demo-api.kalshi.co/trade-api/v2` (resolves; `external-api.demo.kalshi.co` per docs).
  - WebSocket: `wss://api.kalshi.com/trade-api/ws/v2` (per docs; not used by this read-only study).
- Market-data endpoints to enumerate and pull resolved markets at scale:
  - `GET /markets` (filters: `status`, `event_ticker`, `series_ticker`, `tickers`, `min/max_close_ts`, `min/max_settled_ts`, `min/max_created_ts`, `min_updated_ts`; `limit` default 100, max 1000; `cursor`)
  - `GET /markets/{ticker}`
  - `GET /events`, `GET /events/{event_ticker}`, `GET /events/multivariate`
  - `GET /series/{series_ticker}`, `GET /series`
  - `GET /markets/trades` (filters `ticker`, `min_ts`, `max_ts`, `limit` max 1000, `cursor`)
  - `GET /series/{series_ticker}/markets/{ticker}/candlesticks` (`start_ts`, `end_ts`, `period_interval` in {1, 60, 1440} minutes)
  - Orderbook endpoint for current bids/asks.
  [OFFICIAL: docs index and reference pages]
- Pulling RESOLVED/SETTLED markets: use `GET /markets` with the settled-timestamp filters (`min_settled_ts`/`max_settled_ts`) and read `result` plus `settlement_ts`. The market object exposes `status`, `result`, `settlement_ts`, `settlement_value_dollars`, pricing (`yes_bid_dollars`, `yes_ask_dollars`, `no_bid_dollars`, `no_ask_dollars`, `last_price_dollars`), volume/OI (`volume_fp`, `open_interest_fp`, `liquidity_dollars`), and rules text (`rules_primary`, `rules_secondary`). Many numeric fields are dollars/`_fp` (fixed-point string) variants in the current schema.
- Authentication: API key ID plus RSA private key, request signing with RSA-PSS / SHA-256. Headers `KALSHI-ACCESS-KEY` (key ID), `KALSHI-ACCESS-TIMESTAMP` (ms), `KALSHI-ACCESS-SIGNATURE`. Signed message is `timestamp + HTTP_METHOD + path` (path without query parameters). [OFFICIAL] Read-only public market data is largely accessible, but signing should be implemented to get higher rate tiers and avoid anonymous throttling.
- Rate limits: token-bucket. Most requests cost 10 tokens. Tier budgets (tokens/sec, Read / Write): Basic 200/100 up to higher tiers. 429 on exceed with no cooldown; bucket refills. Endpoint costs via `GET /account/endpoint_costs`. [OFFICIAL] STALENESS FLAG: tier names/budgets change.
- Pagination: cursor-based. Pass `?cursor={value}` from the prior response; stop when the returned cursor is null/absent. [OFFICIAL]
- Historical/bulk retrieval (IMPORTANT for a scale study): live endpoints only cover roughly a 3-month window; older records move to dedicated historical endpoints partitioned by timestamp. Cutoffs via `GET /historical/cutoff`. Partitions: markets + candlesticks by `market_settled_ts`, trades by `trades_created_ts`, orders by `orders_updated_ts`; events and series stay on the original endpoints. Historical endpoints: `GET /historical/markets`, `/historical/markets/{ticker}`, `/historical/markets/{ticker}/candlesticks`, `/historical/trades`, `/historical/fills`, `/historical/orders`. Same cursor pagination, read-only at scale. [OFFICIAL: https://docs.kalshi.com/getting_started/historical_data] PRACTICAL FLAG: a resolved-market study older than about 3 months MUST hit the `/historical/*` endpoints; querying live `/markets` for old tickers will miss them. Build the loader to check `GET /historical/cutoff` and route by `settled_ts`/`created_ts`.
- Third-party historical datasets: a commercial dataset of every trade and market since launch is advertised (Lychee, https://lycheedata.com/guides/kalshi-historical-data). Kalshi publishes a Market Data page (https://kalshi.com/market-data). Contract terms/rules are published per series as PDFs in a public S3 bucket (https://kalshi-public-docs.s3.amazonaws.com/contract_terms/).

---

## 6. Data-quality and survivorship concerns specific to Kalshi

- Voided/cancelled markets: `result = void` pays neither side; exclude from outcome statistics (a void is not a 0/1 outcome and corrupts any naive YES-win-rate calc) but retain for selection analysis.
- Zero-volume / never-traded markets: a large share of listed markets never trade or have negligible `volume_fp`. Including them inflates the universe with contracts that have no realizable price path and no fillable liquidity. Filter on volume/OI/liquidity thresholds and report the count dropped.
- Early closes: markets can close before nominal expiration (`can_close_early` flag; `close_time` vs `expected_expiration_time` diverge). Tradeability must key off the actual `close_time`.
- Disputed/amended outcomes: `disputed` to `amended` re-determination restarts the settlement timer and can change `result`. A snapshot taken during the determination window can record a provisional outcome that later flips. Only treat `finalized` markets as ground-truth outcomes.
- Coverage expansion over time: Kalshi received its CFTC designated-contract-market license in November 2020 and launched publicly in July 2021; the mobile app appeared around October 2022; category coverage (economics, weather, politics/elections after 2024, financial-index, sports, crypto) expanded materially through 2023-2025. Implication: the usable sample is heavily back-loaded; early periods are sparse and category-skewed, so any cross-time study has a non-stationary, expanding universe. Treat pre-2023 as thin and define the sample window deliberately.
- Selection/survivorship summary: the live-vs-historical API partition, void contracts, the thin long tail, and the time-expanding category set together mean a naive `GET /markets` pull is NOT a representative or complete census. The defensible universe: route old markets through `/historical/*`, keep only `finalized` markets with a non-void `result`, apply explicit volume/liquidity thresholds, and document dropped counts per filter.

---

## Design implications

Data layer:
- Route by age: query `GET /historical/cutoff` first, then split pulls between live `/markets` and `/historical/markets` on `settled_ts`. Do not assume one endpoint is a full census.
- Treat only `finalized` markets with `result in {yes, no}` as labeled outcomes; carry `void` separately; never use an outcome read during `determined`/`disputed`/`amended`.
- Enforce a clean lookahead barrier: tradeability cutoff = `close_time`; outcome-knowledge time = `settlement_ts` (with `settlement_timer_seconds` as the determination-window length). The hours-to-day gap between them is the lookahead hazard.
- Store the schema's `_fp` and `_dollars` fields exactly as returned; parse to decimal, do not float-round prematurely (cent-level precision matters for the fee model).
- Apply explicit volume/liquidity/early-close filters and persist the dropped-row counts as a survivorship audit artifact.

Cost model:
- Implement the fee as a per-fill function `fee = round_up_to_cent( k * C_fill * P * (1 - P) )`, with `k = 0.07` taker / `0.0175` maker general, `k = 0.035` taker for INX/NASDAQ100 (and any other series flagged in the current PDF). The per-fill round-up, not the notional, is the dominant small-order cost.
- Drive `k` from a DATED, versioned coefficient table keyed by series, read from the live fee PDF at study time, with the effective date recorded. Do not hardcode the special-market roster.
- Add the bid-ask spread as a separate, EMPIRICAL cost component derived from `yes_bid`/`yes_ask` (or candlestick bid/ask), not a constant; spreads are wide and one-sided on the thin long tail, exactly where naive backtests overstate fillability.
- For the kill gate: the fee is small near the tails but the per-fill 1-cent round-up dominates small trades and the spread dominates on thin markets. Model both and stress the gate against a pessimistic fill-count assumption.

Open verification item before the gate fires: open https://kalshi.com/docs/kalshi-fee-schedule.pdf in a real browser and visually confirm the coefficient (0.07 / 0.0175 / 0.035), the per-fill round-up wording, the special-market roster, and the printed effective date.

---

## Source list
OFFICIAL:
- Fees pointer and maker mechanic: https://help.kalshi.com/trading/fees ; fee PDF https://kalshi.com/docs/kalshi-fee-schedule.pdf (anti-bot blocked programmatically); https://kalshi.com/fee-schedule
- Pricing/probability: https://help.kalshi.com/en/articles/13823836-how-are-prices-determined ; https://news.kalshi.com/p/how-to-read-probabilities
- Lifecycle: https://docs.kalshi.com/getting_started/market_lifecycle
- API auth: https://docs.kalshi.com/getting_started/quick_start_authenticated_requests
- Endpoints index: https://docs.kalshi.com/llms.txt and api-reference pages under https://docs.kalshi.com/api-reference/
- Rate limits: https://docs.kalshi.com/getting_started/rate_limits.md ; Pagination: https://docs.kalshi.com/getting_started/pagination.md
- Historical data: https://docs.kalshi.com/getting_started/historical_data
- Rulebook/position limits (CFTC): https://www.cftc.gov/filings/orgrules/rules1114248723.pdf
- Contract terms S3: https://kalshi-public-docs.s3.amazonaws.com/contract_terms/
- Market data page: https://kalshi.com/market-data

THIRD-PARTY (corroboration only): https://pm.wiki/learn/kalshi-fees-explained ; https://marketmath.io/blog/kalshi-fees-guide-2026 ; https://www.predictionhunt.com/blog/kalshi-fees-complete-guide-2026 ; https://whirligigbear.substack.com/p/makertaker-math-on-kalshi ; https://lycheedata.com/guides/kalshi-historical-data ; https://en.wikipedia.org/wiki/Kalshi

---

## Live-API verification (2026-06-15)

The data model below was confirmed against the live API at `https://api.elections.kalshi.com/trade-api/v2`, read-only and unauthenticated. Raw fixtures are saved under the study's gitignored `data/recon/`.

Market object field names (current schema, dollars and fixed-point variants):
- Identity: `ticker`, `event_ticker`, `series_ticker` (null on auto-generated multivariate collections), `mve_collection_ticker`, `mve_selected_legs`.
- Classification: `market_type` (e.g. `binary`), `strike_type`, `custom_strike`, `title`, `yes_sub_title`, `no_sub_title`, `rules_primary`, `rules_secondary`, `response_price_units` (e.g. `usd_cent`).
- Timing: `open_time`, `close_time`, `expiration_time`, `expected_expiration_time`, `latest_expiration_time`, `settlement_ts`, `settlement_timer_seconds`, `created_time`, `updated_time`, `can_close_early`.
- Outcome: `status` (observed `finalized`), `result` (observed `yes`/`no`; also `void`/`scalar`), `settlement_value_dollars`.
- Prices (decimal strings, in DOLLARS despite `response_price_units = usd_cent`): `last_price_dollars`, `yes_bid_dollars`, `yes_ask_dollars`, `no_bid_dollars`, `no_ask_dollars`, `previous_price_dollars`, `previous_yes_bid_dollars`, `previous_yes_ask_dollars`, `notional_value_dollars`.
- Sizes/liquidity (fixed-point decimal strings; fractional trading is enabled): `volume_fp`, `volume_24h_fp`, `open_interest_fp`, `liquidity_dollars`, `yes_bid_size_fp`, `yes_ask_size_fp`.

Confirmed facts:
- The market object's `yes_bid_dollars`/`yes_ask_dollars`/`last_price_dollars` are the TERMINAL (post-close) values. The price at a decision time before close must come from the candlestick or trades history via `price_as_of(t)`, NOT from the market object. This is a load-bearing design constraint.
- The close-to-settlement gap is real and visible: a sampled market closed at 2026-06-12T22:49:39Z and settled at 2026-06-12T22:55:43Z (`settlement_timer_seconds = 300`).
- `GET /historical/cutoff` works on this host and returned `market_settled_ts = 2026-04-16`: markets settled before that date are served only by the `/historical/*` endpoints. Routing by `settled_ts` against the live cutoff is confirmed-necessary.
- `category` is exposed on the series and event objects (observed: Economics, Politics, Sports, Entertainment, Financials). `mutually_exclusive` is on the event object (the event-cluster dependence is real and machine-readable).
- A large share of recent same-day settled markets are auto-generated multivariate (`KXMVE...`) contracts with null/zero volume: the never-traded survivorship hazard is the dominant filter, confirming the fillable-universe-as-primary decision.
- Parse all `_dollars` and `_fp` fields from their string form to Decimal; do not float-round before the fee computation.
- HISTORICAL ENDPOINT FILTER QUIRK (verified 2026-06-15): the live `GET /markets` honors `min_settled_ts`/`max_settled_ts`, but `GET /historical/markets` IGNORES them (requesting a 2024-06 window returned markets settled 2026-04-15, just before the cutoff) and returns markets in DESCENDING settled order from the cutoff. Tried `min_ts`/`max_ts` and `order=asc` with no effect; the docs do not specify the correct parameter. Consequence for the loader: the settled window is enforced CLIENT-SIDE on every row (`ingest.pull_settled`), with a descending early-stop for the historical segment. This keeps any snapshot window-correct, but a full pre-cutoff pull of an OLD window is inefficient (it scans back from the cutoff). Resolving the correct historical filter parameter (or a bulk historical export) is a Phase 2 prerequisite before the full study pull.
