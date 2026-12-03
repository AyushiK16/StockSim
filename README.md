# StockSim

Educational virtual stock trading, market intelligence, portfolio analytics and financial learning. No real financial transactions.

The shared infrastructure, Person 1's trading module, and Person 3's analytics/learning module are integrated. Person 2's news/sentiment module remains pending integration.

## Read before starting

1. [Shared ownership and integration contract](docs/CONTRACT.md)
2. [Setup and branch workflow](docs/SETUP.md)
3. [Current and target API contracts](docs/API.md)

Use the same StockSim master prompt with your own `PERSON_NUMBER`, `CURRENT_TASK` and `CURRENT_STAGE`. Also give your assistant `docs/CONTRACT.md` and `docs/API.md`: they map the master prompt to the existing repository and distinguish implemented interfaces from targets.

| Person | Branch | Responsibility |
| --- | --- | --- |
| 1 | `feature/trading` | Shared infrastructure, database models, trading, navigation and integration coordination |
| 2 | `feature/intelligence` | News and sentiment analysis |
| 3 | `feature/analytics` | Portfolio analytics and financial learning |

The previous stocks/trading/portfolio division is superseded by this ownership map. The existing portfolio display is part of Person 1's trading module, not Person 3's risk analytics module.

## Repository layout

- `frontend/src/`: React/Vite with TypeScript; shared entry points, API client and components belong to Person 1.
- `frontend/src/trading/`: dashboard, Stocks, Trade and Portfolio pages, a small shared display helper, and trading styling.
- `frontend/src/intelligence/`: Person 2's module directory.
- `frontend/src/analytics/`: Person 3's module directory.
- `backend/app/`: the one FastAPI application, shared database setup and models.
- `backend/app/routers/`, `services/`, `schemas/`: existing backend organization; module ownership is defined in the contract.
- `backend/tests/`: existing backend tests and shared fixtures.
- `data/stocks.json` and `data/prices.json`: clearly labelled USD/NASDAQ sample catalogue and artificial daily price observations.
- `docs/`: shared setup, ownership and API agreements.

Keep the existing `backend/app/` layout rather than creating a second application or duplicate flat backend files. Exact path mappings are in the contract.

## What currently runs

- FastAPI with SQLAlchemy, Pydantic, SQLite, a shared session dependency and a single demo user.
- Database initialization with a starting cash balance of `10000` USD; restarts preserve balances and existing stock prices.
- Stock browsing/search, source-labelled quotes and historical price charts.
- Virtual market buys/sells, weighted average cost, exact remaining cost basis, realised/unrealised P&L, and transaction history.
- Basic limit orders with cash/share reservations, favourable-price fills, cancellation and persistent order history.
- Watchlists, account dashboard and recorded portfolio-performance charts.
- React routes `/dashboard`, `/stocks`, `/trade?ticker=AAPL`, `/portfolio`, `/analytics` and `/learning`, strict TypeScript, Tailwind CSS 4, Recharts and one shared Axios client.
- Portfolio/sector allocation, concentration alerts, source-labelled daily price-history risk estimates and non-mutating hypothetical scenarios.
- Financial lessons, server-graded quizzes and learning progress/attempts persisted in the shared database.

Default `MARKET_MODE=mock` requires no API keys. Quotes start from sample data; **Advance demo market & check limits** explicitly moves simulated prices. Limits are checked on placement and manual processing, not by a background scheduler. Optional Finnhub quotes are labelled delayed; provider failures display stored prices but disable execution rather than trading on a silent fallback.

## Implementation status

Person 1's implementation is a local educational simulator: no authentication, real money, broker orders, fees, short selling, partial fills or currency conversion. Stock and wallet currencies must match. Unit average prices are rounded to four decimals; exact remaining cost basis is stored separately so repeated purchases/partial sales do not invent or lose P&L through rounding.

`backend/app/database_setup.py` initializes new databases and upgrades the known original starter schema without resetting existing balances, holdings or trades. Quote metadata/cost-basis columns are added to older aligned databases. Missing sample history is seeded separately from account performance: the account chart records actual observations, not invented returns before shares were owned.

The dashboard and all trading flows work without the intelligence module. Analytics and learning are available in the shared navigation; the footer marks only market intelligence as pending. [API.md](docs/API.md) publishes the implemented interfaces and preserves the remaining teammate targets; [CONTRACT.md](docs/CONTRACT.md) lists exact models/ownership and integration paths.

Run `python -m pytest` in `backend/` with its virtual environment active, and `npm run build` in `frontend/`. [SETUP.md](docs/SETUP.md) includes a complete browser walkthrough and optional provider configuration.

## Run locally

Use Python 3.11+ and Node.js 22.12+.

Backend, from the repository root:

```sh
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

Frontend, in another terminal from the repository root:

```sh
cd frontend
npm ci
cp .env.example .env
npm run dev
```

Copy environment examples only on first setup; do not overwrite an existing local `.env`.

Frontend: http://localhost:5173. Backend docs: http://localhost:8000/docs.

See [SETUP.md](docs/SETUP.md) for Windows activation, verification, environment settings and integration steps. Never commit credentials, local databases, virtual environments or dependencies. Keep `main` stable; develop on your assigned branch and merge reviewed pull requests.
