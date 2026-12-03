# API and shared data contracts

## Status and conventions

Trading, intelligence and analytics/learning endpoints below are integrated into the shared application.

Base URL: `http://localhost:8000/api`. Runtime schema and request forms: `http://localhost:8000/docs`.

- One demo user, ID 1; no authentication. Run locally for educational use, not real trading or production accounts.
- JSON uses snake_case and numeric money. Python calculations use Decimal; persisted monetary values use `Numeric(14,4)` with four-decimal `ROUND_HALF_UP` rounding. The UI normally displays two currency decimals.
- Tickers are trimmed and uppercased. Timestamps are ISO 8601 UTC; UI times are browser-local.
- Application errors: `{"detail":"message","code":"ERROR_CODE"}`. Validation failures use FastAPI's HTTP 422 `detail` list. Unknown tickers/orders are 404; insufficient available funds/shares or mismatched currencies are 400; non-open cancellation is 409; unavailable execution quotes are 503.
- Individual data source labels are `live`, `delayed`, `historical`, `simulated` or `sample`. Analytics aggregates may use `mixed` with a `data_sources` list; absent risk history uses `unavailable`. Do not infer live data from a response timestamp.
- The old `symbol`, `avg_cost`, `prev_close` and quote `price` aliases are removed. Use `ticker`, `average_price`, `previous_close` and `current_price`.

## Shared frontend client

`frontend/src/api/api.ts` default-exports the one Axios client. From a module page import it from `../api/api`. The client already includes `/api` in its base URL (`VITE_API_URL`); use request paths such as `/news`, not `/api/news`.

Use typed Axios calls and read `response.data`. Failures become an Error with a readable `message` and string `code`; exported `ApiError` describes it, but caught unknown values still require normal TypeScript narrowing.

Trading wrappers/types are in `api/stocks.ts`, `api/portfolio.ts` and `api/trading.ts`. Reuse the shared client; do not create another base-URL configuration.

## Implemented endpoints

| Method | Path | Response / behavior |
| --- | --- | --- |
| GET | `/api/health` | `{"status":"ok"}` |
| GET | `/api/stocks?q=apple` | Stock array; optional case-insensitive literal company/ticker search |
| GET | `/api/stocks/{ticker}/quote` | Stock object; provider/cache updates may be persisted, never trades |
| GET | `/api/stocks/{ticker}/history` | `{ticker,currency,points:[{timestamp,price,data_source}]}` chronological observations |
| POST | `/api/stocks/advance` | `{message}`; explicitly advances simulated quotes in mock mode only |
| GET | `/api/portfolio` | Portfolio summary and holdings below; read-only account valuation |
| GET | `/api/portfolio/transactions` | Executed transaction array, newest first |
| GET | `/api/portfolio/history` | `{currency,points:[{timestamp,cash_balance,holdings_value,total_value,data_sources}]}` chronological actual account observations |
| GET | `/api/portfolio/watchlist` | Current user's saved Stock objects |
| POST | `/api/portfolio/watchlist` | Body `{ticker}`; returns Stock; idempotent |
| DELETE | `/api/portfolio/watchlist/{ticker}` | HTTP 204; idempotent |
| GET | `/api/trade/orders` | Current user's Order objects, newest first |
| POST | `/api/trade/orders` | Validated order body below; returns Order with HTTP 201 |
| POST | `/api/trade/orders/{order_id}/cancel` | Cancels own OPEN order, returns updated Order |
| POST | `/api/trade/orders/process` | `{filled_order_ids:[],notices:[]}`; refreshes held/open-order quotes, evaluates own pending limits and records account value |

### Stock

Required master fields: `id`, `ticker`, `name`, `sector`, `current_price`, `previous_close`.

Additional fields: `currency`, `exchange`, `data_source`, nullable `as_of`, nullable `notice`, and boolean `can_trade`.

The bundled catalogue is USD/NASDAQ: AAPL, MSFT, GOOGL, AMZN, TSLA, NVDA, META and NFLX. A fresh database uses sample prices. Quotes come from shared `Stock` rows, not an independent module database. Unknown legacy tickers can be preserved with missing prices/metadata; a quote without usable prices returns 503 rather than an invented value. The browse endpoint lists stocks with available current and previous prices.

In `MARKET_MODE=live`, a configured Finnhub key enables provider quotes, conservatively labelled `delayed`; `as_of` is the provider's timestamp, not fetch time. Successful results are cached for `QUOTE_TTL_SECONDS`. Missing credentials, failed requests or invalid provider values preserve stored quotes with an explanatory notice and `can_trade: false`. Both the UI and execution service reject trading on this fallback. Nothing executes real financial transactions.

In mock mode, sample/simulated quotes are executable. Switching from provider mode does not silently relabel an old provider price; explicitly advancing the demo market starts a simulated path.

### Stock history and demo advancement

`data/prices.json` contains 90 artificial weekday observations per bundled stock, ending 2026-11-27. They are deterministic trend/sine examples, not verified exchange data; final two sample points match the seed catalogue. They are seeded idempotently with source `sample`. Explicit market advancement appends source `simulated` observations. It follows a deterministic repeating percentage path, not a forecast.

Provider observations are stored with their actual timestamps/source. The history API never joins artificial observations into a provider series: sample/simulated current stocks return artificial history; provider stocks return provider/historical observations only. An empty or short provider series is valid; it is not replaced by invented history. Benchmark data is not bundled, so beta cannot be assumed available.

`POST /stocks/advance` changes prices only. It does not itself fill orders; the frontend follows it with `POST /trade/orders/process`. In live mode, advancing the demo market returns 503 without modifying prices.

### Portfolio and Holding

Portfolio fields:

`cash_balance`, `currency`, `reserved_cash`, `available_cash`, `invested_value`, `current_value`, `total_value`, `realized_profit_loss`, `unrealized_profit_loss`, `total_profit_loss`, `profit_loss_percentage`, `holdings`.

Holding master fields:

`stock_id`, `ticker`, `quantity`, `average_price`, `current_price`, `invested_value`, `current_value`, `profit_loss`.

Additional Holding fields: `name`, `sector`, `previous_close`, `currency`, `data_source`, `reserved_quantity`, `available_quantity`.

Calculations:

- Wallet cash includes cash reserved by OPEN buy limits; `available_cash = cash_balance - reserved_cash`.
- `current_value = quantity * current_price` for a holding; the portfolio field is the sum of held market values.
- `invested_value` is the exact remaining purchase cost, not a recomputation from a rounded unit average. `Holding.cost_basis` preserves it; legacy/manual holdings without that value derive it from their stored quantity/average.
- `average_price` is the weighted unit cost rounded to four decimals. Partial sales retain that displayed average. Use `invested_value`/`cost_basis` for accounting to avoid rounding drift.
- Partial sales allocate remaining cost proportionally, rounding the allocation to four decimals; the unsold balance retains the exact remainder. Full liquidation allocates all remaining cost. Realised P&L is sale proceeds minus allocated cost.
- Holding `profit_loss = current_value - invested_value` (unrealised). Portfolio total P&L is realised plus unrealised.
- `total_value = cash_balance + current_value`; reserved cash is not added a second time.
- `profit_loss_percentage = unrealized_profit_loss / invested_value * 100`, or zero with no remaining cost basis. This is a holding return, not an account/deposit-adjusted return.

Portfolio GETs use stored quotes without placing orders, refreshing provider prices or adding account history. Explicit processing refreshes held quotes. Missing held prices cause a meaningful 503 valuation error; they are not replaced with purchase prices. A complete account observation is required for a fill; processing explains and skips fills when an existing holding cannot be valued.

### Order requests, reservations and fills

Example request:

```json
{"ticker":"AAPL","transaction_type":"BUY","quantity":2,"order_type":"LIMIT","limit_price":198}
```

- `transaction_type`: `BUY` or `SELL`; `order_type`: `MARKET` or `LIMIT`.
- Quantity must be a strict integer from 1 through 2147483647. Booleans, fractions and numeric strings are rejected.
- LIMIT requires a positive finite `limit_price`, at most four decimal places and compatible with `Numeric(14,4)`.
- MARKET must omit `limit_price`, including null. Client execution prices and extra fields are rejected.
- Market orders fill at the server's eligible current quote. Marketable limits fill immediately at that quote: buy at/below limit, sell at/above limit.
- Unmarketable buy limits reserve `quantity * limit_price`; sell limits reserve shares. Reservations are derived from OPEN orders; ownership/actual cash change only on a fill.
- Other orders cannot consume reserved funds/shares. Processing excludes the filling order's own reservation when checking availability.
- Cancelling an OPEN order releases reservations without adding a transaction. Filled/cancelled orders remain in history.
- SQLite writes are serialized and wallet, cost basis, holdings, transaction, order and account observation commit or roll back together.
- Stock and wallet currencies must match (`CURRENCY_MISMATCH` on new orders); no FX conversion is implied. Processing skips an order if its stock currency no longer matches. Existing mixed-currency holdings produce a valuation error rather than an incorrect combined total.
- No partial fills, shorts, fees, market-hours enforcement or background processing. Pending limits are checked on placement and explicit `/trade/orders/process` calls. A favourable crossing that occurred between manual checks is not reconstructed later.

Order response fields:

`id`, `ticker`, `transaction_type`, `order_type`, `quantity`, nullable `limit_price`, `status` (`OPEN`, `FILLED`, `CANCELLED`), nullable `filled_price`, nullable `transaction_id`, `created_at`, nullable `filled_at`.

### Transactions and observed performance

Transaction fields preserve the master contract:

`id`, `ticker`, `transaction_type`, `quantity`, `price`, `total_amount`, `timestamp`, plus `realized_profit_loss` (null on buys).

`total_amount = quantity * price`. Only executions create transactions; pending/cancelled orders do not. Database records link `stock_id` to `Stock.id`; ticker is obtained by joining the shared stock table.

Account history is recorded on successful fills and explicit refresh/process actions, plus one initial observation when prices permit. It begins with the actual account, not hypothetical returns before its holdings existed. Each observation includes price-source labels; cash-only virtual observations use `simulated`. All history/watchlist/order/transaction APIs are user-isolated through the shared demo-user dependency.

## News and sentiment (integrated)

- `GET /api/news`
- `GET /api/news/{ticker}`
- `GET /api/sentiment/{ticker}`
- `GET /api/sentiment/{ticker}/history`

News fields: `id`, `ticker`, `headline`, `summary`, `source`, `published_at`, `sentiment`, `sentiment_score`, `category`, `is_sample`.

News is bundled sample data from `data/news.json`, scored with VADER and deduplicated by ticker/normalised headline. `/news` accepts `ticker`, `category`, `sentiment`, `search`, `limit` (1–100) and `offset`; results are newest first. Tickers are trimmed/uppercased, category/search matching ignores case, and tickers without news return 404.

VADER compound scores range from -1 to 1: scores at least 0.05 are positive, at most -0.05 negative, otherwise neutral. Summaries average article scores; history averages scores per news date. Sentiment is classification, not a price prediction. The frontend independently loads shared stock history for the chart and displays its actual source labels; unavailable prices leave a sentiment-only chart. News needs no external API key or database migration.

## Analytics and learning (integrated)

- `GET /api/analytics/portfolio`
- `GET /api/analytics/sectors`
- `GET /api/analytics/risk`
- `POST /api/analytics/scenarios`
- `GET /api/learning/lessons`
- `GET /api/learning/progress`
- `POST /api/learning/progress`
- `GET /api/learning/quizzes`
- `POST /api/learning/quizzes/submit`

### Portfolio, sectors and risk

Analytics reads the same stored holdings, stock metadata and exact remaining cost basis as the trading portfolio; it does not fetch provider quotes or mutate account state. Missing held quotes or mixed wallet/stock currencies return 503 rather than valuing at purchase cost.

`/analytics/portfolio` returns `total_value`, `cash_balance`, `invested_value`, `total_profit_loss`, `profit_loss_percentage`, `diversification_score`, `risk_level`, `asset_allocation`, `holdings`, `data_source` and `data_sources`. In this analytics response, `total_profit_loss` is **unrealised holding P&L**, unlike the trading portfolio's realised-plus-unrealised field. Its percentage divides unrealised P&L by remaining cost basis. Equity weights divide by equity market value; portfolio weights include cash. Monetary analytics outputs are rounded to two decimals.

`/analytics/sectors` returns `{total_equities_value,sector_count,data_source,data_sources,sectors}` with market value, cost basis, P&L, equity/portfolio allocation percentages and tickers per sector.

Diversification is an educational concentration heuristic, not a prediction: cash-only scores 0, one stock scores 15; otherwise round `(1 - sum(equity_weight²)) * 100 + min(5 * sector_count, 20)`, clamped to 10–100. Risk is High for one stock or a maximum equity weight of at least 60%; Moderate for a maximum weight of at least 35% or at most two sectors; otherwise Low. Cash-only is labelled `Low (100% Cash)`. Alerts explain stock/sector concentration and educational recommendations.

`/analytics/risk` returns the score/rating, alerts and `metrics`. Statistical estimates require at least five common UTC dates across current holdings. The final observation per day is used, missing dates are not filled, and sample/simulated history is never combined with provider history in one estimate. Returns are weighted by current equity values, not actual past ownership. Annualised volatility uses sample standard deviation and 252 trading days; maximum drawdown includes the initial baseline; daily 95% VaR is the fifth percentile of signed returns. Correlation requires multiple stocks; undefined coefficients are null. Beta is null because no benchmark is configured. Insufficient/incompatible history returns null statistics and an explanation.

Sample/simulated estimates are educational examples, **not real-world market risk or observed account returns**. Inspect `metrics.data_source`, `data_sources`, `observations_used` and `methodology_note`.

### Hypothetical scenarios

```json
{"scenario_type":"single_stock_drop","shock_pct":-10,"target_ticker":"AAPL"}
```

`scenario_type` accepts `market_drop`, `single_stock_drop`, `sector_drop` or `correlated_drop`; `shock_pct` is a finite percentage from -90 through 90. Single-stock scenarios require a held `target_ticker`; sector/correlated scenarios require a held `target_sector`. Missing/unknown targets return 422. Correlated scenarios apply the same shock to all holdings in the selected sector; they do not infer a statistical correlation model.

Results include baseline/simulated account values, unchanged cash, total impact and per-position changes, with `is_simulation: true` and source `simulated`. No orders, balances or holdings are changed.

### Lessons, progress and quizzes

- `GET /learning/lessons` returns `{total,lessons}` with stable lesson IDs, category, content and key takeaway.
- `GET /learning/progress` returns completed lesson IDs/count/percentage and saved quiz attempts for the current demo user.
- `POST /learning/progress` accepts `{"lesson_id":"nse-and-bse","completed":true}` and returns updated progress; `false` undoes completion.
- `GET /learning/quizzes` accepts optional `lesson_id` and returns questions/options without answer keys.
- `POST /learning/quizzes/submit` accepts `{"lesson_id":"nse-and-bse","answers":{"q-nse-1":0,"q-nse-2":1}}`. Supply exactly the returned question IDs, each with a strict integer option index. Missing/extra questions or invalid indices return 422 without saving an attempt; unknown lessons return 404.
- Submission returns score, percentage, pass status and per-question feedback. All answers must be correct to pass; passing automatically completes the lesson. Failed attempts are also saved.

`LearningProgress` and `QuizAttempt` are declared in shared `app.models`; normal application startup creates missing tables in the existing database without resetting trading data. Requests do not create a second database or issue table-creation commands.
