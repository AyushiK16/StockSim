# StockSim backend

Python 3.11+ is required. Run these commands from `backend/`:

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

The API is available at `http://localhost:8000/api`; interactive API docs are at
`http://localhost:8000/docs`. Startup creates the tables and seeds demo user ID 1
(`demo@stocksim.local`) and its portfolio only if absent. Restarting preserves
existing balances and holdings. There is no authentication yet: every endpoint
uses the demo-user dependency.

## Configuration

Settings load from `backend/.env`; environment variables take precedence.

| Setting | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./stocksim.db` | SQLAlchemy database URL; SQLite file is relative to the working directory. |
| `FINNHUB_API_KEY` | empty | Reserved for future live market integration. |
| `MARKET_MODE` | `mock` | `mock` or `live`; live is intentionally unavailable. |
| `QUOTE_TTL_SECONDS` | `60` | Reserved for future quote caching; mock quotes do not use a cache. |
| `STARTING_BALANCE` | `10000` | Decimal cash balance when a new demo portfolio is first seeded. |
| `FRONTEND_ORIGIN` | `http://localhost:5173` | Allowed CORS origin. |

PostgreSQL works without application-code changes. Create an empty database and
set, for example:

```dotenv
DATABASE_URL=postgresql+psycopg://stocksim:password@localhost:5432/stocksim
```

The psycopg driver is included in `requirements.txt`. Monetary database columns
use `Numeric(14,4)` and Python `Decimal`; conversion to JSON numbers happens only
in response schemas. Stored timestamps round-trip as timezone-aware UTC values,
including on SQLite.

## Implemented API

- `GET /api/health`: `{"status":"ok"}`.
- `GET /api/stocks/{symbol}/quote`: fixed mock quote; symbols are trimmed and
  uppercased. Prices: AAPL 200, MSFT 400, GOOGL 150, AMZN 180, TSLA 250,
  NVDA 120, META 500, NFLX 600. Previous close is price minus 2; quotes include
  change, percentage change, UTC fetch time, and `is_stale: false`.
- `GET /api/portfolio`: the current demo user's cash balance and holdings
  (`symbol`, `quantity`, `avg_cost`).

Application errors use `{"detail":"Human-readable message","code":"ERROR_CODE"}`.
Unknown symbols return HTTP 404 with `SYMBOL_NOT_FOUND`. `MARKET_MODE=live`
returns HTTP 503 with `MARKET_DATA_UNAVAILABLE`; it never falls back silently.
Trading intentionally has no endpoints yet. The `/trade` router and its service,
schema, and test modules are reserved for the trading developer. Mock quotes
are not persisted or cached; price snapshot storage is defined for future work.

## Tests

With the virtual environment active, from `backend/`:

```sh
pytest
```

Tests use isolated in-memory SQLite, dependency overrides, and an exercised
application lifespan; they do not connect to the configured database or network.
The shared `client` and `db_session` fixtures are in `tests/conftest.py`.

## Frontend

In another terminal, from `frontend/`:

```sh
npm ci
cp .env.example .env
npm run dev
```

The frontend defaults to `http://localhost:5173` and calls this API at
`http://localhost:8000/api`.
