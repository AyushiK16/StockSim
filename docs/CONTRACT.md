# Shared development contract

## Scope and authority

Use the StockSim master prompt for product requirements and this document for repository-specific paths and ownership. This replaces the previous A: stocks / B: trading / C: portfolio split. Person 1 owns all existing stock browsing, trading and portfolio-display code.

One repository, one React application, one FastAPI application, one SQLite database. No real trading, separate module applications, separate databases, microservices or Docker.

Person 1's shared infrastructure/trading and Person 3's analytics/learning modules are integrated: TypeScript/Tailwind/Recharts frontend, one Axios client, decimal-safe market/limit orders, portfolio/history/watchlists, labelled sample/provider quotes, risk/scenario analysis and persistent learning. Person 2's intelligence pages/router remain pending integration; no fake pages replace them.

## Master-prompt path mapping

The backend already uses an `app` package. Keep it; do not create parallel copies of shared files.

| Master prompt path | Path in this repository |
| --- | --- |
| `backend/main.py` | `backend/app/main.py` |
| `backend/database.py` | `backend/app/db.py`; session and user dependencies are in `backend/app/deps.py` |
| `backend/models.py` | `backend/app/models.py` |
| `backend/trading.py` | Existing `backend/app/routers/{stocks,trading,portfolio}.py`, their services and schemas |
| `backend/intelligence.py` | Person 2 creates `backend/app/routers/intelligence.py` |
| `backend/analytics.py` | Person 3 creates `backend/app/routers/analytics.py` |
| `backend/learning.py` | Person 3 creates `backend/app/routers/learning.py` |
| `frontend/src/App.tsx`, `main.tsx` | Implemented at those paths |
| `frontend/src/index.css` | Tailwind entry stylesheet; shared layout styles remain in `App.css` and base styles in `styles/tokens.css` |
| `frontend/src/api/api.ts` | Shared default-exported Axios client |
| `frontend/src/trading/` | Dashboard, StocksPage, TradePage, PortfolioPage, shared display helpers and `trading.css` |
| Root `.env.example` | Existing `backend/.env.example` and `frontend/.env.example`; keep environment files beside their applications |

The shared client is the default export from `frontend/src/api/api.ts`. From a module page, import it with `import api from '../api/api'`. Its base URL is `VITE_API_URL` or `http://localhost:8000/api`; request paths must not prepend `/api` again. Use its normal typed Axios methods and read `response.data`; see [API.md](API.md) for error handling and existing response types.

## Ownership

### Person 1: trading and shared infrastructure

- `frontend/src/App.tsx`, `main.tsx`, `index.css`, shared styles, `components/`, `api/` and `trading/`.
- Frontend entry HTML, Vite/TypeScript/Tailwind configuration, `package.json` and `package-lock.json`.
- `backend/app/main.py`, `config.py`, `db.py`, `database_setup.py`, `deps.py`, `errors.py`, `models.py` and package initializers.
- Existing stock, trading and portfolio routers, services and schemas.
- Existing stock, trading, portfolio and database-migration tests; shared `backend/tests/conftest.py` and integration tests.
- `backend/requirements.txt`, `.gitignore`, environment examples, READMEs and shared `docs/`.
- `data/stocks.json` and `data/prices.json`.

Person 1 coordinates shared contract changes and integration, not implementation or repair of everyone else's features.

### Person 2: intelligence

- `frontend/src/intelligence/`, including future `News.tsx`, `Sentiment.tsx` and module styling.
- Future `backend/app/routers/intelligence.py`.
- If necessary, matching `backend/app/services/intelligence.py`, `schemas/intelligence.py` and `backend/tests/test_intelligence.py`.
- `data/news.json` when created, using the shared news contract and explicit sample labelling.

### Person 3: analytics and learning

- `frontend/src/analytics/`, including implemented `RiskDashboard.tsx`, `LearningHub.tsx`, response types and module styling.
- Implemented `backend/app/routers/analytics.py` and `learning.py`.
- If necessary, matching analytics/learning services, schemas and module tests.
- Lesson and quiz content kept with the learning module; shared model additions require Person 1's coordination.

Do not create every optional helper in advance. Keep small modules together until a split is genuinely useful.

## Protected shared files

Persons 2 and 3 must not independently edit Person 1's files, especially application entry points, navigation, the shared API client, database/models, dependencies, shared fixtures and contracts. Request the exact shared change and obtain approval first. Person 1 must likewise coordinate edits to module-owned files. Each developer owns fixes in their own module after integration.

Dependencies such as VADER, Pandas and NumPy must be requested through Person 1's shared requirements update. Do not introduce another sentiment method, database or framework independently.

## Shared interfaces before feature development

[API.md](API.md) preserves the master prompt's field names and endpoint targets. Do not silently rename/remove them or use the old starter responses as the final schema.

Before dependent work, Person 1 publishes the implemented shared models and request/response schemas. Person 2 confirms ticker/company links, news fields and price-history access. Person 3 confirms holdings, wallet, transaction, sector, benchmark/history and learning-persistence requirements. All three confirm the contract together.

Implemented shared models in `app.models`:

| Model | Fields |
| --- | --- |
| User | `id`, `email`, `created_at` |
| Portfolio | `id`, `user_id`, `cash_balance`, `currency` |
| Stock | `id`, `ticker`, `name`, `sector`, `current_price`, `previous_close`, `currency`, `exchange`, `data_source`, `quote_as_of`, `quote_fetched_at`, `simulation_step` |
| Holding | `id`, `portfolio_id`, `stock_id`, `quantity`, `average_price`, nullable legacy/manual `cost_basis` |
| Transaction | `id`, `portfolio_id`, `stock_id`, `transaction_type`, `quantity`, `price`, `total_amount`, `realized_profit_loss`, `timestamp` |
| PriceSnapshot | `id`, `stock_id`, `price`, `previous_close`, `timestamp`, `data_source` |
| Watchlist | `id`, `user_id`, `stock_id`, `created_at` |
| Order | `id`, `portfolio_id`, `stock_id`, `transaction_type`, `order_type`, `quantity`, `limit_price`, `status`, `filled_price`, `transaction_id`, `created_at`, `filled_at` |
| PortfolioSnapshot | `id`, `portfolio_id`, `timestamp`, `cash_balance`, `holdings_value`, `total_value`, `data_sources` |
| LearningProgress | `id`, `user_id`, `lesson_id`, `completed`, `completed_at`; unique per user/lesson |
| QuizAttempt | `id`, `user_id`, `lesson_id`, `score`, `total_questions`, `submitted_at` |

Join holdings, transactions and snapshots to `Stock` through `stock_id` to obtain ticker/company/sector metadata. Holdings are unique per portfolio/stock; watchlist entries are unique per user/stock. SQLite foreign keys are enabled. Money uses Decimal/`Numeric(14,4)` with four-decimal rounding; timestamps round-trip in UTC. `Holding.cost_basis` preserves actual remaining purchase cost independently of rounded `average_price`; use it or the portfolio API's `invested_value` for financial calculations. Legacy costs are backfilled from the only stored quantity/average information available.

The demo wallet and supplied NASDAQ stocks use USD. New orders reject mismatched wallet/stock currencies, pending mismatches are skipped, and mixed-currency holdings are not summed as if equivalent. Unknown legacy tickers remain preserved with unavailable quotes/`Unknown` metadata; no prices are invented.

`app.database_setup.initialize_database` seeds missing demo records and upgrades the original/previous aligned schema atomically. It preserves existing balances/prices, adds quote/cost metadata and initializes account observations only when all holdings can be valued in the wallet currency.

OPEN buy limits reserve quantity times limit price; OPEN sell limits reserve shares. Actual cash/ownership changes only on a fill. The trading service serializes SQLite writes so orders cannot spend other reservations or oversell. Limits fill on placement or explicit processing, not in a background task. The frontend's refresh/advance controls call processing explicitly.

Learning completion and quiz attempts persist through the shared database/session with `LearningProgress` and `QuizAttempt` in `app.models`. Startup creates missing tables through the existing metadata initialization; routers neither declare fallback models nor create tables during requests.

`PriceSnapshot` and `/api/stocks/{ticker}/history` provide dated source-labelled observations. `data/prices.json` supplies 90 artificial weekday points per sample ticker; it is not verified market history or a benchmark. Demo advancement adds simulated observations; optional Finnhub quotes add provider observations. The API keeps artificial and provider chart series separate. No benchmark series is bundled: Persons 2/3 must check source/time alignment and suitability rather than assume beta/correlation/VaR inputs exist. `PortfolioSnapshot` records actual account valuations, not hypothetical pre-purchase returns.

## Integration conventions

- Run the backend from `backend/` as `uvicorn app.main:app --reload`.
- Import shared dependencies from `app.deps`, shared models from `app.models`, and the database base/session infrastructure from `app.db`.
- A module exposes `router`; it does not instantiate FastAPI or register itself in the central app.
- Existing routers have prefixes without `/api`; `main.py` supplies `/api` at registration. Keep that convention for all modules. Analytics and learning routers use `/analytics` and `/learning` prefixes respectively.
- The intelligence router has no router-level prefix; its handler paths are `/news`, `/news/{ticker}`, `/sentiment/{ticker}` and `/sentiment/{ticker}/history`. Person 1 supplies `/api` on registration, as for existing routers. Never double-prefix an endpoint.
- Persons 2 and 3 provide module filenames, router imports, component exports, desired UI routes, dependency requests and verification instructions. Person 1 performs central router/navigation registration.
- Target page exports are default `News`, `Sentiment`, `RiskDashboard` and `LearningHub` components. Target UI routes: `/news`, `/sentiment`, `/analytics` and `/learning`; news/sentiment pages must support selecting a ticker without altering shared navigation themselves.
- Once their real files are merged, Person 1 registers the routers and adds the agreed page imports/routes/navigation. Until then the trading shell shows an integration-status footer, not broken links. Module developers provide their completed default exports and exact imports; do not create duplicate apps, navigation or shared clients.
- Pages use the shared API client and handle loading, empty and error states. Keep module CSS scoped; do not restyle global navigation from a module.
- Use Python Decimal and suitable SQLAlchemy numeric columns for balances, trade amounts and average costs. JSON financial fields remain numbers. Do not round intermediate calculations using binary floating-point money.
- Normalize tickers consistently; use timezone-aware UTC timestamps. Validate positive quantities/prices and keep wallet/holding/transaction updates atomic.
- Current application errors use `detail` and `code`; request-validation failures use FastAPI's `detail` list. Keep consumers compatible with both.
- Identify every source as live, delayed, historical, simulated or sample. Never imply fixed sample quotes are live. Sentiment is classification, not a prediction; insufficient risk data produces an explanation, not invented metrics.

## Development and handoff

1. All developers clone the same repository; branch names and commands are in [SETUP.md](SETUP.md).
2. Shared infrastructure, trading and analytics/learning are integrated. Review published models/API before dependent development; benchmark data remains unavailable and analytics does not fabricate beta.
3. Develop within owned files against confirmed interfaces; use clearly labelled sample data where real inputs are unavailable.
4. Verify the module independently, document commands/results and submit a reviewed pull request. Do not directly commit to `main` or force-push shared branches.
5. Trading and analytics/learning are integrated; intelligence remains pending. Verify frontend-to-API-to-database behavior incrementally and run the complete master-prompt user journey once all modules are connected.
