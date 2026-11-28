# StockSim backend

This is the project's one FastAPI application. The shared backend entry point is `app/main.py`, with database setup in `app/db.py`, shared dependencies in `app/deps.py` and models in `app/models.py`.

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

API documentation: http://localhost:8000/docs. Use SQLite and the shared demo-user/session dependencies. No API key is needed for existing sample quotes. `MARKET_MODE=live` is not implemented.

Current endpoints are health, a fixed sample quote and portfolio retrieval. Trading, news/sentiment, risk analytics and learning APIs still require implementation. Current models/field names have not been migrated to the master-prompt targets.

Person 1 owns shared infrastructure and existing stock/trading/portfolio code. Person 2 adds the intelligence router; Person 3 adds analytics/learning routers. Do not create separate FastAPI applications or databases, and do not register routers in `app/main.py` without Person 1's coordination.

With dependencies installed and the virtual environment active, run `python -m pytest` from this directory. Existing tests use isolated in-memory SQLite. Exercise implemented endpoints through the running application as well; target documentation does not prove an endpoint exists.
