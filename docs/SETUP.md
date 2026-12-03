# Setup and team workflow

## Requirements

- Python 3.11+.
- Node.js 22.12+ and npm.
- Git and access to the team's one GitHub repository.
- No paid API subscription or API key is required for the default sample/simulated trading mode.

The frontend uses React/Vite with strict TypeScript, Tailwind CSS 4 and Recharts. One `tsconfig.json` covers the source and Vite configuration; `src/index.css` imports Tailwind and shared base styles. No separate Tailwind configuration file is needed. Do not create another frontend application.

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
| `STARTING_BALANCE` | `10000` | Initial USD demo-user cash; does not reset existing balances on restart. |
| `MARKET_MODE` | `mock` | Keyless sample/simulated demo; `live` enables optional Finnhub quote requests. |
| `FINNHUB_API_KEY` | empty | Optional provider key; never commit it or expose it in frontend variables. |
| `QUOTE_TTL_SECONDS` | `60` | Lifetime of successfully fetched provider quotes in the local cache. |
| `FRONTEND_ORIGIN` | `http://localhost:5173` | Allowed frontend CORS origin; match the browser's origin exactly. |

Use SQLite for this project; do not provision an additional database. Coordinate shared dependency changes through Person 1.

Startup creates missing tables, seeds demo user ID 1 and a USD portfolio, and inserts missing stocks from `data/stocks.json`. Existing balances, holdings, transactions and stock prices are preserved. There is no authentication or currency conversion.

Optional provider mode: set `MARKET_MODE=live` and `FINNHUB_API_KEY` in `backend/.env`, then restart the backend. [Finnhub quote documentation](https://finnhub.io/docs/api/quote) describes the provider API. Quotes are labelled delayed, with the provider's timestamp; real-time delivery is not guaranteed. Missing/failed/invalid provider responses leave stored prices visible with a notice and disable execution. Switch to mock mode for keyless demo trading; if stored quotes came from provider mode, explicitly advance the demo market to start a labelled simulated path.

### Upgrading an existing starter database

`app/database_setup.py` upgrades the original SQLite starter schema automatically and adds quote/cost metadata to the previous aligned schema. It preserves row IDs, financial amounts and UTC times. Legacy holding costs derive from stored quantity/average information; new fills maintain exact remaining cost separately from rounded average price. Labelled stock-history fixtures are seeded independently of actual account-performance observations.

The upgrade runs in one SQLite transaction. If a legacy record violates the new integrity constraints, startup fails and the original schema/data remain intact; resolve the invalid record with Person 1 rather than deleting the database or weakening the constraint. Unknown legacy tickers are retained without inventing current prices, so quotes/valuations for those holdings return HTTP 503 until valid metadata/prices are supplied.

Stop other processes using the database and keep a backup before any schema upgrade. This helper handles the known original starter schema, not arbitrary future migrations. Future model changes still require a documented migration; never reset another developer's data automatically.

The sample catalogue in `data/stocks.json` has top-level `data_source: "sample"`, `currency: "USD"`, `exchange: "NASDAQ"` and a `stocks` list. JSON prices use Decimal. Existing current quotes are not reset on restart. `data/prices.json` adds 90 artificial weekday observations per ticker, ending 2026-11-27; these trend/sine examples are not real exchange data. Seeding is idempotent and does not overwrite stored observations.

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

All module pages are `.tsx` files. Person 1's existing pages are in `src/trading/`; Persons 2 and 3 use `src/intelligence/` and `src/analytics/`. Module pages import the shared Axios client from `../api/api`; it already supplies the `/api` base path. Error and response conventions are documented in [API.md](API.md).

## Verify the trading module

With the backend running:

```sh
curl http://localhost:8000/api/health
curl http://localhost:8000/api/stocks/aapl/quote
curl http://localhost:8000/api/portfolio
```

Expected: health is `ok`; the quote returns `ticker: "AAPL"`, `current_price: 200`, `previous_close: 198`, `currency: "USD"` and `data_source: "sample"` for an unchanged sample database. A fresh portfolio has cash `10000`, currency `USD` and empty holdings. Existing portfolios/stock prices may differ. These quotes are sample data, not live Indian-market prices.

Open `/dashboard`, `/stocks`, `/trade` and `/portfolio`. The stock search, forms, watchlist, charts, order history and portfolio now call the real local backend. `/trade?ticker=MSFT` selects a ticker; the old `symbol` parameter is removed.

### Keyless browser walkthrough

Use mock mode. These example prices assume a fresh, unchanged demo database; do not delete an existing database just to match the examples.

1. Open the dashboard. A new wallet starts with virtual USD 10000; check the source labels and empty-state explanations.
2. Open Stocks, search `Apple`, select AAPL, inspect its labelled price chart and add it to the watchlist.
3. Follow Trade and buy two shares with a market order. Verify wallet cash decreases by the actual server execution amount and holdings/transactions appear.
4. Place a buy LIMIT for one share below the current quote (198 against an unchanged 200 sample quote). Verify it remains OPEN and reserves cash without creating a transaction.
5. Click **Advance demo market & check limits**. The first sample step lowers prices by 2%, so the example limit fills at 196, not 198. Verify the reservation releases and the weighted average/cost basis update.
6. Sell part of the holding with a market order. Verify realised and unrealised P&L remain separate, and the rounded unit average does not introduce a cost-basis/P&L discrepancy.
7. Place a sell LIMIT above the current quote, verify shares are reserved, then cancel it from Portfolio. Ownership/cash must not change; available shares must return.
8. Try to overspend or sell reserved/excess shares. The order must fail without changing holdings, wallet or execution history.
9. Inspect the portfolio's recorded account chart, transactions and order history. Pending/cancelled orders are not transactions. Reload and confirm persistence; remove a watchlist entry and confirm its removal persists.
10. Resize to a phone-width window and navigate between trading, analytics, learning, news and sentiment. Tables scroll inside their panels.

Pending limits are evaluated on placement and explicit **Refresh quotes & check limits** calls; there is no background scheduler and no reconstruction of crossings between checks. All orders are full-fill or unfilled, with no fees, shorts or FX conversion. Account history records observations from this account, not hypothetical returns before it held shares.

Existing checks:

```sh
# From backend/, with the virtual environment active:
python -m pytest
```

```sh
# From frontend/:
npm run build
```

`npm run build` checks TypeScript before building. Use `npm run typecheck` to check types without generating a production bundle. Vite's development server alone does not report all TypeScript errors.

Backend tests use isolated in-memory or temporary-file SQLite and sample market inputs, including legacy migration/rollback scenarios. They do not access real providers or your configured local database. Tests and builds do not replace exercising a completed feature through the running application.

### Verify news and sentiment

Install the updated backend requirements in the existing virtual environment, then restart the backend; `vaderSentiment` is required. No API key or database migration is needed for bundled sample news.

1. Open **News** (`/news`), select a ticker, filter sentiment/category and search headlines. Check the sample labels and no-results state.
2. Open **Sentiment** (`/sentiment`), change tickers and inspect counts, average scores and the chart. Sentiment is not a price prediction.
3. Sample/simulated prices must be identified as artificial; provider observations retain their actual source labels. Missing price history leaves sentiment visible.
4. Check both pages at phone width, then revisit Analytics and Learning to confirm shared navigation still works.

### Verify analytics and learning

Install the updated backend requirements in the existing virtual environment, then restart the backend. This installs pandas/NumPy and creates missing learning tables without resetting the trading database. No `.env` replacement or database deletion is needed.

1. Open **Analytics** from the shared navigation (`/analytics`). With no holdings, check cash-only allocation and the insufficient-history explanation.
2. Buy stocks through Trade, then revisit Analytics. Check quantities, current values, exact cost basis and sectors against Portfolio.
3. Run market, single-stock and sector scenarios. The correlated-holdings option applies the shock to the chosen sector's holdings. Check the projected impact, then revisit Portfolio: cash, holdings and transactions must remain unchanged.
4. Inspect statistical metrics and source labels. Seeded history is artificial `sample` data, not real exchange history or realised account performance. Estimates require five common daily observations; beta remains unavailable without a benchmark.
5. Open **Learning** (`/learning`), filter a category, and check that the displayed lesson belongs to it.
6. Mark a lesson complete, reload and confirm it remains complete; undo completion. Submit a quiz, inspect grading feedback, then reload to check the saved attempt. A perfect quiz automatically completes the lesson.
7. Check both pages at phone width. Lesson titles remain readable, quiz options remain usable, and the analytics table scrolls inside its panel.

Focused regression command, from `backend/` with the virtual environment active:

```sh
python -m pytest tests/test_analytics_learning.py -v
```

## Working together

- Use the same master prompt with your own person number; supply the local contract and API documentation too.
- All three modules are integrated against the published models/API; coordinate shared-interface changes with their owners.
- Request shared dependency/model/client/navigation changes from Person 1. Do not independently edit protected files.
- Commit only relevant owned files and explicitly agreed shared changes; push your assigned feature branch and open a reviewed pull request to `main`.
- Include module setup, API/component integration details, dependency requests and observed verification results in the pull request.
- Keep credentials, `.env`, databases, virtual environments, `node_modules` and build output local. Environment examples must contain no secrets.
- Keep all integrated flows working and verify the complete master-prompt user journey before merging shared changes.
