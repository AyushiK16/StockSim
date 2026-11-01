OWNERSHIP
A (stocks): routers/stocks.py, services/market.py, schemas/stocks.py, tests/test_stocks.py, frontend api/stocks.js, pages/StocksPage.jsx, components/stocks/
B (trading): routers/trading.py, services/trading.py, schemas/trading.py, tests/test_trading.py, api/trading.js, pages/TradePage.jsx, components/trading/
C (portfolio): routers/portfolio.py, services/portfolio.py, schemas/portfolio.py, tests/test_portfolio.py, tests/test_e2e.py, api/portfolio.js, pages/PortfolioPage.jsx, components/portfolio/
FROZEN (change only via a PR titled "contract: ..." that all three approve): config.py, db.py, models.py, errors.py, deps.py, main.py, tests/conftest.py, main.jsx, App.jsx, api/client.js, styles/tokens.css, docs/CONTRACT.md

RULES
- Money is Decimal in Python. Convert to float only in response schemas, so JSON money fields are numbers.
- Symbols are trimmed and uppercased on input.
- Every endpoint uses Depends(get_db) and Depends(get_current_user).
- Raise only the exceptions in errors.py.
- Response fields may be added, never renamed or removed.
- Tests never touch the network; they run with MARKET_MODE=mock.
- Components never call axios directly; they use api/*.js. Every page handles loading, error and empty states. No global CSS edits; each component has its own .css file.
- Cross-feature link: the Trade button on the Stocks page navigates to /trade?symbol=SYMBOL, and TradePage reads the "symbol" query param.

API (all under /api)
A: GET /stocks/search?q= -> [{symbol, description}]
A: GET /stocks/popular -> [quote]
A: GET /stocks/{symbol}/quote -> quote
B: POST /trade/buy and POST /trade/sell, body {symbol, quantity} -> {transaction, cash_balance, holding}
C: GET /portfolio -> summary with holdings
C: GET /portfolio/transactions?limit=50 -> [transaction]
