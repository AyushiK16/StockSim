# Setup and team workflow

## Requirements

- Python 3.11+.
- Node.js 22.12+ and npm.
- Git and access to the team's one GitHub repository.
- No paid API subscription or API key is required for the existing fixed sample quotes.

The current frontend is JavaScript/JSX. Person 1 still needs to configure TypeScript, Tailwind and Recharts before the target module pages are integrated. Do not create another frontend application.

## Clone and branch

Clone the actual team repository, then enter its directory. Do not create three separate repositories. From the cloned repository root:

```sh
git switch main
git pull --ff-only origin main
```

Create only your assigned branch, if it does not already exist:

| Person | Command |
| --- | --- |
| 1 | `git switch -c feature/trading` |
| 2 | `git switch -c feature/intelligence` |
| 3 | `git switch -c feature/analytics` |

For an existing branch, switch to it instead; if it is remote-only, use `git switch --track origin/feature/trading` with your assigned branch name. Pull existing remote branch changes with `git pull --ff-only` after switching.

Before starting new work, ensure your own changes are committed, then synchronize with stable `main` using a normal merge:

```sh
git fetch origin
git merge origin/main
```

Coordinate conflicts in shared files with their owner. Never reset or force-push someone else's work. Read [CONTRACT.md](CONTRACT.md) before editing.

## Backend

From the repository root:

```sh
cd backend
python3 -m venv .venv
```

Activate on macOS/Linux:

```sh
source .venv/bin/activate
```

Activate on Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install and run from `backend/`:

```sh
python -m pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

In PowerShell use `Copy-Item .env.example .env` instead of `cp`. Copy the example only on first setup; preserve any existing `.env`.

API: http://localhost:8000. Interactive docs: http://localhost:8000/docs. The correct entry point is `app.main:app`, not `main:app`.

### Backend configuration

Settings read `backend/.env`; process environment variables take precedence.

| Variable | Existing default | Meaning |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./stocksim.db` | Local SQLite database; relative to the working directory, so launch from `backend/`. |
| `STARTING_BALANCE` | `10000` | Initial demo-user cash; does not reset existing balances on restart. |
| `MARKET_MODE` | `mock` | Fixed sample quotes. `live` is currently unavailable and returns HTTP 503. |
| `FINNHUB_API_KEY` | empty | Reserved for a future provider integration, not needed for sample mode. |
| `QUOTE_TTL_SECONDS` | `60` | Reserved for future caching. |
| `FRONTEND_ORIGIN` | `http://localhost:5173` | Allowed frontend CORS origin; match the browser's origin exactly. |

Use SQLite for this project; do not provision an additional database. Existing dependencies are preserved in this documentation-only preparation.

Startup creates tables, demo user ID 1 and its portfolio if missing. There is no authentication. Preserve local databases; model changes are not automatically applied to existing tables by table creation. Person 1 must document an appropriate migration or explicitly approved demo reset if the schema changes. Never delete another developer's data automatically.

## Frontend

In a second terminal, from the repository root:

```sh
cd frontend
npm ci
cp .env.example .env
npm run dev
```

Again, copy the example only on first setup. The frontend uses `VITE_API_URL=http://localhost:8000/api`; restart Vite after changing it. Do not put secrets in `VITE_` variables because they are exposed to the browser.

Open http://localhost:5173. Use that hostname consistently with `FRONTEND_ORIGIN`; `127.0.0.1` and `localhost` are different browser origins. If Vite selects another port, free port 5173 or coordinate the CORS setting.

## Verify the existing starter

With the backend running:

```sh
curl http://localhost:8000/api/health
curl http://localhost:8000/api/stocks/aapl/quote
curl http://localhost:8000/api/portfolio
```

Expected: health is `ok`; the sample quote returns normalized `AAPL` with price `200`; a fresh portfolio has cash `10000` and empty holdings. Existing portfolios may have different balances. These US ticker quotes are fixed sample data, not live Indian-market prices.

In the browser, navigate between Stocks, Trade and Portfolio. These are existing placeholder pages. `/trade?symbol=MSFT` displays the selected symbol; it does not execute a trade.

Existing checks:

```sh
# From backend/, with the virtual environment active:
python -m pytest
```

```sh
# From frontend/:
npm run build
```

Backend tests use isolated in-memory SQLite and sample market inputs; they must not access a real provider or the configured local database. Tests and builds do not replace exercising a completed feature through the running application.

## Working together

- Use the same master prompt with your own person number; supply the local contract and API documentation too.
- Person 1 completes shared schema/frontend alignment. Persons 2 and 3 confirm dependencies before relying on unimplemented target contracts.
- Request shared dependency/model/client/navigation changes from Person 1. Do not independently edit protected files.
- Commit only relevant owned files and explicitly agreed shared changes; push your assigned feature branch and open a reviewed pull request to `main`.
- Include module setup, API/component integration details, dependency requests and observed verification results in the pull request.
- Keep credentials, `.env`, databases, virtual environments, `node_modules` and build output local. Environment examples must contain no secrets.
- Integrate in stages: working trading/shared infrastructure, intelligence, analytics/learning, then the complete master-prompt user journey.
