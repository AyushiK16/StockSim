# StockSim backend

This is the project's one FastAPI application. The entry point is `app/main.py`, engine/session setup is in `app/db.py`, startup initialization/migration is in `app/database_setup.py`, shared dependencies are in `app/deps.py` and models are in `app/models.py`.

Read these shared documents before development:

- [Setup, environment variables and verification](../docs/SETUP.md)
- [Ownership and master-prompt path mappings](../docs/CONTRACT.md)
- [Current versus target API contracts](../docs/API.md)

## Quick start

From `backend/`, using Python 3.11+:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

Copy `.env.example` only on first setup. Windows activation is documented in the shared setup guide.

API documentation: http://localhost:8000/docs. Use SQLite and the shared demo-user/session dependencies. No API key is needed for default sample/simulated trading. Optional `MARKET_MODE=live` uses Finnhub quotes, labelled delayed; missing/failed provider quotes are display-only and cannot execute trades.

Implemented APIs cover stock search/quotes/history, explicit demo price advancement, wallet/holdings valuation, market and basic limit orders, reservations/cancellation, executed transactions, watchlists, observed account history, portfolio/sector/risk analytics, hypothetical scenarios, lessons, progress and server-graded quizzes. Analytics uses the shared holdings, exact cost basis and source-labelled history; pandas and NumPy are included in `requirements.txt`. See the exact payloads and money rules in the shared API document.

Startup seeds missing sample records and upgrades the known starter schema atomically. Existing balances, prices and financial records are retained. `data/prices.json` is artificial stock history, not account returns; account observations begin with the actual account and are recorded on fills/explicit refreshes. Exact remaining holding cost is stored separately from rounded unit average prices.

Pending limits are evaluated only on placement and explicit `/api/trade/orders/process` calls; no scheduler, partial fills, fees, FX conversion or real broker connection. News/sentiment is integrated under `/api/news` and `/api/sentiment/{ticker}`, using bundled sample news and the `vaderSentiment` dependency in `requirements.txt`.

Person 1 owns shared infrastructure and existing stock/trading/portfolio code. Person 2 adds the intelligence router; Person 3 adds analytics/learning routers. Do not create separate FastAPI applications or databases, and do not register routers in `app/main.py` without Person 1's coordination.

With dependencies installed and the virtual environment active, run `python -m pytest` from this directory. Tests use isolated SQLite and controlled provider responses, covering migration/rollback, exact cost/P&L, reservations, concurrency, ownership, unavailable data and currency mismatches. Use the browser walkthrough in the setup guide as well; tests alone do not demonstrate the complete UI journey.
