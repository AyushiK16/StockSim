import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  getPortfolio,
  getPortfolioHistory,
  getWatchlist,
  type PortfolioResponse,
  type PortfolioHistory,
} from "../api/portfolio";
import type { StockResponse } from "../api/stocks";
import { getOrders } from "../api/trading";
import {
  AccountSummary,
  errorMessage,
  MarketControls,
  money,
  ValueChart,
} from "./shared";

export default function Dashboard() {
  const [portfolio, setPortfolio] = useState<PortfolioResponse | null>(null);
  const [history, setHistory] = useState<PortfolioHistory | null>(null);
  const [watchlist, setWatchlist] = useState<StockResponse[]>([]);
  const [openOrders, setOpenOrders] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  async function load() {
    setLoading(true);
    setError("");
    try {
      const [account, observations, watched, orders] = await Promise.all([
        getPortfolio(),
        getPortfolioHistory(),
        getWatchlist(),
        getOrders(),
      ]);
      setPortfolio(account);
      setHistory(observations);
      setWatchlist(watched);
      setOpenOrders(orders.filter((order) => order.status === "OPEN").length);
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setLoading(false);
    }
  }
  useEffect(() => {
    void load();
  }, []);
  return (
    <div className="page-stack">
      <div className="page-heading">
        <div>
          <p className="eyebrow">Practice. Observe. Learn.</p>
          <h1>Trading dashboard</h1>
          <p>Your demo account at a glance.</p>
        </div>
        <Link className="button" to="/stocks">
          Explore stocks
        </Link>
      </div>
      <MarketControls onRefresh={load} />
      {loading && <p role="status">Loading dashboard…</p>}
      {error && (
        <div className="error" role="alert">
          <p>{error}</p>
          <button onClick={() => void load()}>Retry</button>
        </div>
      )}
      {portfolio && (
        <>
          <AccountSummary portfolio={portfolio} />
          <section className="panel">
            <h2>Account activity</h2>
            <p>
              {portfolio.holdings.length} holding(s) · {openOrders} pending
              order(s)
            </p>
            <p className="muted">
              Holdings are valued using the latest available quotes. Sample or
              simulated sources are not real-time market prices. Cash reserved
              by pending limits is included in wallet and account totals.
            </p>
            <Link to="/portfolio">
              View holdings, average prices, P&L and order history
            </Link>
          </section>
        </>
      )}
      {history && (
        <section className="panel">
          <h2>Observed account value</h2>
          <p className="muted">
            Recorded account history, not a backtest. Observations begin with
            this account and are saved on trades and explicit refresh/process
            actions; sources are included in the table.
          </p>
          <ValueChart
            points={history.points}
            valueKey="total_value"
            currency={history.currency}
          />
        </section>
      )}
      <section className="panel">
        <h2>Watchlist</h2>
        {watchlist.length ? (
          <ul className="watchlist">
            {watchlist.map((stock) => (
              <li key={stock.ticker}>
                <Link to={`/trade?ticker=${encodeURIComponent(stock.ticker)}`}>
                  {stock.ticker}
                </Link>
                <span>
                  {money(stock.current_price, stock.currency)} ·{" "}
                  {stock.data_source}
                </span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="empty">
            Your watchlist is empty. Save stocks from{" "}
            <Link to="/stocks">Explore stocks</Link>.
          </p>
        )}
        <Link to="/stocks">Manage watchlist and inspect stock charts</Link>
      </section>
    </div>
  );
}
