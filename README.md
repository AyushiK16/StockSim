# StockSim

Educational virtual stock trading, market intelligence, portfolio analytics and financial learning. No real financial transactions.

This is the shared starting repository for three developers. It is not a completed implementation of the master project specification.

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

- `frontend/src/`: existing React/Vite frontend; shared entry points, API client and components belong to Person 1.
- `frontend/src/trading/`: Person 1's future module pages; existing trading-related pages remain in `frontend/src/pages/` until Person 1 migrates them.
- `frontend/src/intelligence/`: Person 2's module directory.
- `frontend/src/analytics/`: Person 3's module directory.
- `backend/app/`: the one FastAPI application, shared database setup and models.
- `backend/app/routers/`, `services/`, `schemas/`: existing backend organization; module ownership is defined in the contract.
- `backend/tests/`: existing backend tests and shared fixtures.
- `data/`: reserved for documented, clearly labelled demonstration fixtures. No stock-history or news dataset is included yet.
- `docs/`: shared setup, ownership and API agreements.

Keep the existing `backend/app/` layout rather than creating a second application or duplicate flat backend files. Exact path mappings are in the contract.

## What currently runs

- FastAPI with SQLAlchemy, Pydantic, SQLite, a shared session dependency and a single demo user.
- Database initialization with a starting cash balance of `10000`; restarts preserve existing balances.
- `GET /api/health`, fixed sample quotes for eight US tickers, and `GET /api/portfolio`.
- React navigation for `/stocks`, `/trade` and `/portfolio`. These pages are placeholders, not completed trading features.

Current quotes are fixed sample values, not live or historical observations. `MARKET_MODE=live` is not implemented and returns a service-unavailable error. No API key is needed for the current sample mode.

## What is deliberately not changed in this shared preparation

Application code, existing tests, models, dependency manifests, lockfiles and environment examples are preserved. The current frontend is JavaScript/JSX with plain CSS; TypeScript, Tailwind and Recharts setup remains Person 1's next shared-infrastructure task. Existing backend fields such as `symbol` and `avg_cost` have not yet been migrated to the master prompt's `ticker` and `average_price` contract.

Person 1 must implement and validate the shared schema/API alignment, and Persons 2 and 3 must confirm their dependencies before building against it. Target APIs in `docs/API.md` are not claims of working endpoints.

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
