# Shared development contract

## Scope and authority

Use the StockSim master prompt for product requirements and this document for repository-specific paths and ownership. This replaces the previous A: stocks / B: trading / C: portfolio split. Person 1 owns all existing stock browsing, trading and portfolio-display code.

One repository, one React application, one FastAPI application, one SQLite database. No real trading, separate module applications, separate databases, microservices or Docker.

This preparation changes documentation and empty module directories only. Existing source code, models, tests, dependencies and configuration remain unchanged. Target contracts require implementation; they are not a description of the current runtime.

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
| `frontend/src/App.tsx`, `main.tsx` | Currently `App.jsx`, `main.jsx`; Person 1 performs the TypeScript cutover |
| `frontend/src/index.css` | Currently shared `App.css` and `styles/tokens.css`; Person 1 coordinates styling setup |
| `frontend/src/api/api.ts` | Currently `frontend/src/api/client.js`; Person 1 provides the agreed TypeScript client |
| `frontend/src/trading/` | Reserved target directory; current pages are in `frontend/src/pages/` |
| Root `.env.example` | Existing `backend/.env.example` and `frontend/.env.example`; keep environment files beside their applications |

The TypeScript client should retain the current default-client convention and `/api` base URL so module requests do not prepend `/api` a second time. Person 1 must publish the final client interface before module pages depend on it.

## Ownership

### Person 1: trading and shared infrastructure

- `frontend/src/App.*`, `main.*`, shared styles, `components/`, `api/`, `trading/`, and all current `pages/` files.
- Frontend entry HTML, Vite/TypeScript/Tailwind configuration, `package.json` and `package-lock.json`.
- `backend/app/main.py`, `config.py`, `db.py`, `deps.py`, `errors.py`, `models.py` and package initializers.
- Existing stock, trading and portfolio routers, services and schemas.
- Existing stock, trading and portfolio tests; shared `backend/tests/conftest.py` and integration tests.
- `backend/requirements.txt`, `.gitignore`, environment examples, READMEs and shared `docs/`.
- `data/stocks.json` and `data/prices.json` when created.

Person 1 coordinates shared contract changes and integration, not implementation or repair of everyone else's features.

### Person 2: intelligence

- `frontend/src/intelligence/`, including future `News.tsx`, `Sentiment.tsx` and module styling.
- Future `backend/app/routers/intelligence.py`.
- If necessary, matching `backend/app/services/intelligence.py`, `schemas/intelligence.py` and `backend/tests/test_intelligence.py`.
- `data/news.json` when created, using the shared news contract and explicit sample labelling.

### Person 3: analytics and learning

- `frontend/src/analytics/`, including future `RiskDashboard.tsx`, `LearningHub.tsx` and module styling.
- Future `backend/app/routers/analytics.py` and `learning.py`.
- If necessary, matching analytics/learning services, schemas and module tests.
- Lesson and quiz content kept with the learning module; shared model additions require Person 1's coordination.

Do not create every optional helper in advance. Keep small modules together until a split is genuinely useful.

## Protected shared files

Persons 2 and 3 must not independently edit Person 1's files, especially application entry points, navigation, the shared API client, database/models, dependencies, shared fixtures and contracts. Request the exact shared change and obtain approval first. Person 1 must likewise coordinate edits to module-owned files. Each developer owns fixes in their own module after integration.

Dependencies such as VADER, Pandas and NumPy must be requested through Person 1's shared requirements update. Do not introduce another sentiment method, database or framework independently.

## Shared interfaces before feature development

[API.md](API.md) preserves the master prompt's field names and endpoint targets. Do not silently rename/remove them or use the old starter responses as the final schema.

Before dependent work, Person 1 publishes the implemented shared models and request/response schemas. Person 2 confirms ticker/company links, news fields and price-history access. Person 3 confirms holdings, wallet, transaction, sector, benchmark/history and learning-persistence requirements. All three confirm the contract together.

Required shared trading entities: User, Stock, Holding, Transaction and Watchlist, plus wallet/portfolio and basic limit-order storage. The current code has User, Portfolio, Holding, Transaction and PriceSnapshot only. Do not assume missing models or target fields already exist.

Learning completion and quiz attempts must persist through the shared database and session. Person 3 proposes the needed fields; Person 1 coordinates their addition to shared models. Do not store progress in a second database or invent a fallback schema.

Historical observations need ticker, date/time, closing price, provenance and a consistent time basis. Benchmark identity, dates and data suitability must be agreed before beta/correlation/VaR work. No historical-price or news fixture is included in this preparation. Agree fixture formats before creating `data/stocks.json`, `prices.json` and `news.json`; never treat current fixed quotes as historical observations.

## Integration conventions

- Run the backend from `backend/` as `uvicorn app.main:app --reload`.
- Import shared dependencies from `app.deps`, shared models from `app.models`, and the database base/session infrastructure from `app.db`.
- A module exposes `router`; it does not instantiate FastAPI or register itself in the central app.
- Existing routers have prefixes without `/api`; `main.py` supplies `/api` at registration. Keep that convention for all modules. Analytics and learning routers use `/analytics` and `/learning` prefixes respectively.
- The intelligence router has no router-level prefix; its handler paths are `/news`, `/news/{ticker}`, `/sentiment/{ticker}` and `/sentiment/{ticker}/history`. Person 1 supplies `/api` on registration, as for existing routers. Never double-prefix an endpoint.
- Persons 2 and 3 provide module filenames, router imports, component exports, desired UI routes, dependency requests and verification instructions. Person 1 performs central router/navigation registration.
- Target page exports are default `News`, `Sentiment`, `RiskDashboard` and `LearningHub` components. Target UI routes: `/news`, `/sentiment`, `/analytics` and `/learning`; news/sentiment pages must support selecting a ticker without altering shared navigation themselves.
- Pages use the shared API client and handle loading, empty and error states. Keep module CSS scoped; do not restyle global navigation from a module.
- Use Python Decimal and suitable SQLAlchemy numeric columns for balances, trade amounts and average costs. JSON financial fields remain numbers. Do not round intermediate calculations using binary floating-point money.
- Normalize tickers consistently; use timezone-aware UTC timestamps. Validate positive quantities/prices and keep wallet/holding/transaction updates atomic.
- Current application errors use `detail` and `code`; request-validation failures use FastAPI's `detail` list. Keep consumers compatible with both.
- Identify every source as live, delayed, historical, simulated or sample. Never imply fixed sample quotes are live. Sentiment is classification, not a prediction; insufficient risk data produces an explanation, not invented metrics.

## Development and handoff

1. All developers clone the same repository; branch names and commands are in [SETUP.md](SETUP.md).
2. Person 1 completes shared TypeScript/styling/client setup and model/API alignment first. Coordinate that cutover before dependent module development.
3. Develop within owned files against confirmed interfaces; use clearly labelled sample data where real inputs are unavailable.
4. Verify the module independently, document commands/results and submit a reviewed pull request. Do not directly commit to `main` or force-push shared branches.
5. Integrate trading first, intelligence second, analytics/learning third. Verify frontend-to-API-to-database behavior incrementally and run the final master-prompt user journey together.
