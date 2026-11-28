# API and shared data contracts

## Status

This document separates the existing starter API from the master prompt's target interfaces. No source-code or database migration is included in this shared repository preparation. Target endpoints and fields are not implemented merely because they appear here.

Base URL: `http://localhost:8000/api`. Interactive runtime documentation: `http://localhost:8000/docs`.

## Existing starter API

| Method | Path | Current response |
| --- | --- | --- |
| GET | `/api/health` | Object with `status: "ok"` |
| GET | `/api/stocks/{symbol}/quote` | `symbol`, `price`, `change`, `change_pct`, `prev_close`, `fetched_at`, `is_stale` |
| GET | `/api/portfolio` | `cash_balance`, `holdings`; each holding has `symbol`, `quantity`, `avg_cost` |

Quotes normalize whitespace/case. The fixed sample tickers are AAPL, MSFT, GOOGL, AMZN, TSLA, NVDA, META and NFLX. Values are sample, not live; a fetch timestamp is not the timestamp of a real market observation. The current quote response does not yet include explicit provenance fields, so consumers must not infer live data from `is_stale: false`.

Unknown tickers return HTTP 404 with code `SYMBOL_NOT_FOUND`. Selecting unavailable live mode returns HTTP 503 with code `MARKET_DATA_UNAVAILABLE`. Application errors have `detail` (message) and `code`; FastAPI validation failures have a `detail` list.

All current requests use demo user ID 1 through the shared dependency. There is no authentication or real order execution. Trading endpoints, search/popular lists, transaction history, intelligence, analytics and learning are not currently implemented.

## Target shared conventions

Person 1 implements the master-prompt alignment, with confirmation from Persons 2 and 3 before dependent work. Do not silently reuse starter field names as final contracts or maintain competing schemas.

- JSON uses snake_case; financial values are numbers, identifiers are stable, quantities are positive integers for orders.
- Money calculations use Python Decimal and appropriate numeric storage; conversion for JSON occurs at the response boundary.
- Tickers are trimmed/uppercased; timestamps use ISO 8601 with a UTC timezone.
- Currency, exchange, units and provenance must be explicit and consistent before datasets are combined. Do not combine current US samples with Indian equities as if they share a market/currency.
- Each data source is identified as `live`, `delayed`, `historical`, `simulated` or `sample`. Sample news retains `is_sample: true`. Historical inputs also document whether they are real observations or sample observations.
- Missing/insufficient data must be explained; do not substitute fabricated history, risk metrics, news or classifier output.
- Changes to shared fields, request bodies and response structures require coordination. Additional fields are permitted; agreed fields must not be silently renamed or removed.

### Target Stock

Required master-prompt fields:

`id`, `ticker`, `name`, `sector`, `current_price`, `previous_close`.

`id` is the stock identifier referenced by holdings/watchlists. Provenance and market/currency metadata must accompany the relevant dataset/API response.

### Target Holding

Required fields:

`stock_id`, `ticker`, `quantity`, `average_price`, `current_price`, `invested_value`, `current_value`, `profit_loss`.

- `invested_value = quantity * average_price`: cost basis of the remaining holding.
- `current_value = quantity * current_price`.
- `profit_loss = current_value - invested_value`: unrealised P&L of the remaining holding, not realised sale proceeds.

The current starter uses `symbol` and `avg_cost`; these are not yet aligned. Person 1 must migrate models, serializers, callers and affected tests together before dependent modules use the target shape.

### Target Transaction

Required fields:

`id`, `ticker`, `transaction_type`, `quantity`, `price`, `total_amount`, `timestamp`.

`transaction_type` is `BUY` or `SELL`; `total_amount = quantity * price`. Preserve separate realised P&L information when implemented. Pending limit orders are not executed transactions; order status, reservations and execution rules must be agreed before implementation. A rejected/unfilled order must not appear as a completed trade.

### Target News

Required fields:

`id`, `ticker`, `headline`, `summary`, `source`, `published_at`, `sentiment`, `sentiment_score`, `category`, `is_sample`.

`sentiment` is `positive`, `negative` or `neutral`; VADER compound scores range from -1 to 1. Scores must come from the classifier, not manually invented values. Person 2 documents classification thresholds, aggregation, deduplication and empty-result behavior. News sentiment is not a prediction of future returns.

### Target portfolio analytics summary

Required fields:

`total_value`, `cash_balance`, `invested_value`, `total_profit_loss`, `profit_loss_percentage`, `diversification_score`, `risk_level`.

The master prompt's sample numbers are illustrative, not a calculation definition. Before implementation, Persons 1 and 3 agree whether totals include cash, the P&L baseline and treatment of realised returns, and percentage denominators. Person 3 documents score methodology and limitations. Zero/insufficient history must not result in invented beta, correlation or VaR; unavailable metrics need an explicit explanation.

Risk alerts include severity, explanation, affected stock/sector and an educational recommendation. Scenario inputs/outputs must clearly describe hypothetical shocks, not execute trades.

## Target module endpoints

All paths below include `/api` exactly once. They are requirements, not existing routes.

### Person 1: trading and shared data

Own stock browsing/search, quote/history access, portfolio/wallet/holdings, market and basic limit orders, transaction history and watchlists. Publish exact request/response contracts in this document during shared-interface setup. The master prompt does not specify all trading URLs or order bodies; this preparation does not invent them.

The previous contract's unimplemented `/stocks/search`, `/stocks/popular`, `/trade/buy`, `/trade/sell` and `/portfolio/transactions` endpoints are not independently frozen interfaces. Confirm their final definitions with the team before relying on them.

Provide a consistent source of dated stock prices and benchmark observations for Persons 2 and 3; the present sample quote endpoint is not historical-price access.

### Person 2: market intelligence

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/news` | News feed; define category/ticker/filter/pagination parameters before consumers rely on them |
| GET | `/api/news/{ticker}` | News associated with one ticker |
| GET | `/api/sentiment/{ticker}` | Aggregate sentiment for a ticker |
| GET | `/api/sentiment/{ticker}/history` | Dated sentiment aggregates for comparison with price history |

Person 2 publishes aggregate/history response shapes, time windows and filter semantics here with team agreement. Reuse the target News fields; never present sentiment as a trading guarantee.

### Person 3: portfolio analytics

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/analytics/portfolio` | Portfolio summary and allocation using the actual shared portfolio |
| GET | `/api/analytics/sectors` | Sector allocation |
| GET | `/api/analytics/risk` | Risk metrics, data-sufficiency explanations and educational alerts |
| POST | `/api/analytics/scenarios` | Hypothetical stock/sector/market/correlated-holding shocks |

Person 3 publishes scenario request/response shapes, risk methodology, minimum data requirements and historical alignment rules before consumers rely on them. Scenarios must not mutate the portfolio. Distinguish sample history from actual observations.

### Person 3: financial learning

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/learning/lessons` | Lesson catalogue and lesson content |
| GET | `/api/learning/progress` | Current demo user's persisted learning progress |
| POST | `/api/learning/progress` | Persist progress for a valid lesson |
| GET | `/api/learning/quizzes` | Quizzes associated with lessons |
| POST | `/api/learning/quizzes/submit` | Validate answers, score server-side and persist the attempt/progress |

Person 3 defines stable lesson/question IDs and payloads; Person 1 coordinates required shared persistence models. Do not accept client-provided scores as authoritative or reveal quiz answers in a public question payload.

## Integration handoff

Supply the router import, prefix/registration convention, component imports, UI routes, dependencies and observed verification for each module. See [CONTRACT.md](CONTRACT.md) for exact ownership and repository path mappings. Only Person 1 registers routers and changes shared navigation during normal module development.
