# StockSim

Paper-trading simulator monorepo: FastAPI, SQLAlchemy 2, Pydantic 2, and React/Vite with plain component-local CSS. Python 3.11+ and Node.js 22.12+ are recommended.

## Run locally

Backend, from the repository root:

```sh
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

In another terminal, from the repository root:

```sh
cd frontend
npm ci
cp .env.example .env
npm run dev
```

Open http://localhost:5173. API documentation: http://localhost:8000/docs. Health: http://localhost:8000/api/health.

## Current behavior

- Startup creates database tables and ensures demo user `id=1`, `demo@stocksim.local`, has a portfolio. The initial cash balance is `10000`; restarts preserve balances.
- Mock quotes are available for AAPL, MSFT, GOOGL, AMZN, TSLA, NVDA, META, and NFLX. Symbols are trimmed and uppercased. Unknown symbols return a structured 404.
- `GET /api/portfolio` returns the demo user's cash and holdings. All current endpoints use the same replaceable current-user dependency.
- The three frontend routes provide navigable “coming soon” pages. Feature-specific modules and component directories are already present.
- Trading routes, stock search/popular, transaction history, and live market fetching are intentionally not implemented yet. `MARKET_MODE=live` returns the structured market-unavailable error; it never silently serves mock data.

Python money values use `Decimal` and database `Numeric(14,4)` columns. Response schemas serialize money as JSON numbers. SQLite is the default; set `DATABASE_URL` to a PostgreSQL SQLAlchemy URL such as `postgresql+psycopg://user:password@localhost/stocksim` to switch databases. Configuration examples are in `backend/.env.example` and `frontend/.env.example`.

## Verify

```sh
cd backend
source .venv/bin/activate
pytest
```

```sh
cd frontend
npm ci
npm run build
```

Backend tests use isolated in-memory SQLite and mock market data; they do not need Finnhub or a running server.

With the backend running, smoke-check the implemented routes:

```sh
curl http://localhost:8000/api/health
curl http://localhost:8000/api/stocks/aapl/quote
curl http://localhost:8000/api/portfolio
```

The quote response uses numeric prices and normalizes the symbol to `AAPL`; a fresh portfolio has `cash_balance: 10000` and an empty holdings array. In the browser, verify navbar navigation and `/trade?symbol=MSFT`, which displays the selected symbol.

## Parallel development

Read [docs/CONTRACT.md](docs/CONTRACT.md) before branching. It contains the exact ownership map, frozen shared files, rules, and target API. Each owner should confine changes to their feature paths. The listed future endpoints are contracts, not claims that those features are implemented.

The root documentation, dependency manifests/lockfile, package initializers, and shared app styles are established here; coordinate changes to those shared files rather than editing them independently on feature branches. Each page already has its own CSS file. New feature components should keep CSS in the same ownership directory.
