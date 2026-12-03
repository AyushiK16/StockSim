import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { Link } from "react-router-dom";
import {
  getQuote,
  getStockHistory,
  getStocks,
  type StockResponse,
  type StockHistory,
} from "../api/stocks";
import { addWatchlist, getWatchlist, removeWatchlist } from "../api/portfolio";
import {
  errorMessage,
  MarketControls,
  money,
  QuoteDetails,
  ValueChart,
} from "./shared";

export default function StocksPage() {
  const [query, setQuery] = useState("");
  const [stocks, setStocks] = useState<StockResponse[]>([]);
  const [watchlist, setWatchlist] = useState<StockResponse[]>([]);
  const [selected, setSelected] = useState<StockResponse | null>(null);
  const [history, setHistory] = useState<StockHistory | null>(null);
  const [loading, setLoading] = useState(true);
  const [chartLoading, setChartLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [chartError, setChartError] = useState("");
  async function load() {
    setLoading(true);
    setError("");
    try {
      const [catalogue, watched] = await Promise.all([
        getStocks(query),
        getWatchlist(),
      ]);
      setStocks(catalogue);
      setWatchlist(watched);
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setLoading(false);
    }
  }
  useEffect(() => {
    void load();
  }, []);
  useEffect(() => {
    if (!selected) return;
    let active = true;
    setChartLoading(true);
    setChartError("");
    setHistory(null);
    getStockHistory(selected.ticker)
      .then((result) => {
        if (active) setHistory(result);
      })
      .catch((cause: unknown) => {
        if (active) setChartError(errorMessage(cause));
      })
      .finally(() => {
        if (active) setChartLoading(false);
      });
    return () => {
      active = false;
    };
  }, [selected]);
  async function search(event: FormEvent) {
    event.preventDefault();
    await load();
  }
  async function toggleWatch(stock: StockResponse) {
    setBusy(true);
    setError("");
    try {
      if (watchlist.some((item) => item.ticker === stock.ticker))
        await removeWatchlist(stock.ticker);
      else await addWatchlist(stock.ticker);
      setWatchlist(await getWatchlist());
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setBusy(false);
    }
  }
  async function refresh() {
    await load();
    if (selected) {
      try {
        setSelected(await getQuote(selected.ticker));
      } catch (cause) {
        setError(errorMessage(cause));
      }
    }
  }
  return (
    <div className="page-stack">
      <div>
        <h1>Explore stocks</h1>
        <p>
          Browse the USD stock catalogue, inspect labelled price observations,
          and build your watchlist.
        </p>
      </div>
      <MarketControls onRefresh={refresh} />
      <section className="panel">
        <form className="actions" onSubmit={search}>
          <label htmlFor="stock-search">
            Ticker or company
            <input
              id="stock-search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="e.g. AAPL or Apple"
            />
          </label>
          <button disabled={loading}>Search</button>
        </form>
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        {loading ? (
          <p role="status">Loading stocks…</p>
        ) : stocks.length ? (
          <div className="stock-grid">
            {stocks.map((stock) => (
              <article className="stock-card" key={stock.ticker}>
                <h2>
                  <button
                    className="text-button"
                    onClick={() => setSelected(stock)}
                  >
                    {stock.ticker} — {stock.name}
                  </button>
                </h2>
                <p>
                  {stock.sector} · {money(stock.current_price, stock.currency)}
                </p>
                <p className="muted">{stock.data_source}</p>
                <div className="actions">
                  <button
                    className="secondary"
                    disabled={busy}
                    onClick={() => void toggleWatch(stock)}
                  >
                    {watchlist.some((item) => item.ticker === stock.ticker)
                      ? "Remove from watchlist"
                      : "Add to watchlist"}
                  </button>
                  <Link
                    to={`/trade?ticker=${encodeURIComponent(stock.ticker)}`}
                  >
                    Trade
                  </Link>
                </div>
              </article>
            ))}
          </div>
        ) : (
          <p className="empty">No stocks match your search.</p>
        )}
      </section>
      <section className="panel">
        <h2>Price detail</h2>
        {selected ? (
          <>
            <h3>
              {selected.ticker} — {selected.name}
            </h3>
            <QuoteDetails stock={selected} />
            <p className="muted">
              Recorded stock observations, including sample historical prices
              where labelled. Sample data is illustrative, not verified market
              history or a forecast. Sources are shown in the observation table.
            </p>
            {chartLoading && <p role="status">Loading chart…</p>}
            {chartError && (
              <p role="alert" className="error">
                {chartError}
              </p>
            )}
            {history && (
              <ValueChart
                points={history.points}
                valueKey="price"
                currency={history.currency}
              />
            )}
          </>
        ) : (
          <p className="empty">
            Select a stock name above or from your watchlist to inspect its
            quote and price chart.
          </p>
        )}
      </section>
      <section className="panel">
        <h2>Your watchlist</h2>
        {watchlist.length ? (
          <ul className="watchlist">
            {watchlist.map((stock) => (
              <li key={stock.ticker}>
                <button
                  className="text-button"
                  onClick={() => setSelected(stock)}
                >
                  {stock.ticker} — {money(stock.current_price, stock.currency)}
                </button>
                <span className="muted">{stock.data_source}</span>
                <button
                  className="secondary"
                  disabled={busy}
                  onClick={() => void toggleWatch(stock)}
                  aria-label={`Remove ${stock.ticker} from watchlist`}
                >
                  Remove
                </button>
              </li>
            ))}
          </ul>
        ) : (
          <p className="empty">No saved stocks. Add one from the catalogue.</p>
        )}
      </section>
    </div>
  );
}
