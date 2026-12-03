import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { getQuote, type StockResponse } from "../api/stocks";
import { getPortfolio, type PortfolioResponse } from "../api/portfolio";
import {
  placeOrder,
  type OrderRequest,
  type OrderResponse,
} from "../api/trading";
import { errorMessage, MarketControls, money, QuoteDetails } from "./shared";

export default function TradePage() {
  const [params, setParams] = useSearchParams();
  const ticker = (params.get("ticker") || "").trim().toUpperCase();
  const [tickerInput, setTickerInput] = useState(ticker);
  const [quote, setQuote] = useState<StockResponse | null>(null);
  const [portfolio, setPortfolio] = useState<PortfolioResponse | null>(null);
  const [side, setSide] = useState<OrderRequest["transaction_type"]>("BUY");
  const [type, setType] = useState<OrderRequest["order_type"]>("MARKET");
  const [quantity, setQuantity] = useState("1");
  const [limit, setLimit] = useState("");
  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<OrderResponse | null>(null);
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    let active = true;
    setTickerInput(ticker);
    setQuote(null);
    setError("");
    setResult(null);
    setLoading(Boolean(ticker));
    if (!ticker) return;
    Promise.all([getQuote(ticker), getPortfolio()])
      .then(([stock, account]) => {
        if (active) {
          setQuote(stock);
          setPortfolio(account);
        }
      })
      .catch((cause: unknown) => {
        if (active) setError(errorMessage(cause));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [ticker, revision]);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setResult(null);
    const shares = Number(quantity);
    const limitPrice = Number(limit);
    if (!Number.isSafeInteger(shares) || shares <= 0) {
      setError("Quantity must be a positive whole number.");
      return;
    }
    if (
      type === "LIMIT" &&
      (!Number.isFinite(limitPrice) ||
        limitPrice <= 0 ||
        !/^\d+(\.\d{1,4})?$/.test(limit))
    ) {
      setError(
        "Enter a positive limit price with at most four decimal places.",
      );
      return;
    }
    setBusy(true);
    try {
      const order = await placeOrder({
        ticker,
        transaction_type: side,
        quantity: shares,
        order_type: type,
        ...(type === "LIMIT" ? { limit_price: limitPrice } : {}),
      });
      setResult(order);
      const [account, stock] = await Promise.all([
        getPortfolio(),
        getQuote(ticker),
      ]);
      setPortfolio(account);
      setQuote(stock);
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setBusy(false);
    }
  }
  const holding = portfolio?.holdings.find((item) => item.ticker === ticker);
  return (
    <div className="page-stack">
      <div>
        <h1>Place a simulated order</h1>
        <p>
          No real money, broker connection, fees, short selling, or partial
          fills.
        </p>
      </div>
      <MarketControls onRefresh={() => setRevision((value) => value + 1)} />
      <section className="panel">
        <form
          className="actions"
          onSubmit={(event) => {
            event.preventDefault();
            setParams({ ticker: tickerInput.trim().toUpperCase() });
          }}
        >
          <label htmlFor="trade-ticker">
            Stock ticker
            <input
              id="trade-ticker"
              required
              value={tickerInput}
              onChange={(event) => setTickerInput(event.target.value)}
            />
          </label>
          <button disabled={busy || loading}>Load quote</button>
          <Link to="/stocks">Find a stock</Link>
        </form>
      </section>
      {loading && <p role="status">Loading quote and account…</p>}
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {quote && portfolio && (
        <div className="two-columns">
          <section className="panel">
            <h2>
              {quote.ticker} — {quote.name}
            </h2>
            <QuoteDetails stock={quote} />
            <dl>
              <dt>Available cash</dt>
              <dd>{money(portfolio.available_cash, portfolio.currency)}</dd>
              <dt>Reserved cash</dt>
              <dd>{money(portfolio.reserved_cash, portfolio.currency)}</dd>
              <dt>Shares owned / available to sell</dt>
              <dd>
                {holding?.quantity ?? 0} / {holding?.available_quantity ?? 0}
              </dd>
              <dt>Shares reserved for pending sales</dt>
              <dd>{holding?.reserved_quantity ?? 0}</dd>
              <dt>Average cost per share</dt>
              <dd>
                {holding
                  ? money(holding.average_price, holding.currency)
                  : "No holding"}
              </dd>
            </dl>
          </section>
          <section className="panel">
            <h2>Order ticket</h2>
            <form className="order-form" onSubmit={submit}>
              <label htmlFor="order-side">
                Action
                <select
                  id="order-side"
                  value={side}
                  onChange={(event) =>
                    setSide(
                      event.target.value as OrderRequest["transaction_type"],
                    )
                  }
                >
                  <option value="BUY">Buy</option>
                  <option value="SELL">Sell</option>
                </select>
              </label>
              <label htmlFor="order-type">
                Order type
                <select
                  id="order-type"
                  value={type}
                  onChange={(event) =>
                    setType(event.target.value as OrderRequest["order_type"])
                  }
                >
                  <option value="MARKET">Market</option>
                  <option value="LIMIT">Limit</option>
                </select>
              </label>
              <label htmlFor="quantity">
                Quantity (whole shares)
                <input
                  id="quantity"
                  type="number"
                  min="1"
                  step="1"
                  required
                  value={quantity}
                  onChange={(event) => setQuantity(event.target.value)}
                />
              </label>
              {type === "LIMIT" && (
                <label htmlFor="limit-price">
                  Limit price ({quote.currency})
                  <input
                    id="limit-price"
                    type="number"
                    min="0.0001"
                    step="0.0001"
                    required
                    value={limit}
                    onChange={(event) => setLimit(event.target.value)}
                  />
                </label>
              )}
              <p>
                Indicative{" "}
                {type === "LIMIT" ? "limit order value" : "market value"}:{" "}
                {money(
                  Number(quantity) *
                    (type === "LIMIT" ? Number(limit) : quote.current_price),
                  quote.currency,
                )}
              </p>
              <p className="muted">
                {type === "MARKET"
                  ? "Execution uses the server’s current eligible quote, not this indicative price."
                  : "Buy fills at or below your limit; sell fills at or above it. Eligible limits fill immediately, otherwise cash or shares are reserved until manually processed or cancelled."}
              </p>
              <button disabled={busy || loading || !quote.can_trade}>
                {busy
                  ? "Submitting…"
                  : `Place ${side.toLowerCase()} ${type.toLowerCase()} order`}
              </button>
            </form>
          </section>
        </div>
      )}
      {result && (
        <section className="panel" role="status">
          <h2>
            Order #{result.id}: {result.status}
          </h2>
          <p>
            {result.transaction_type} {result.quantity} {result.ticker}
            {result.filled_price !== null
              ? ` at ${money(result.filled_price, quote?.currency)}`
              : " — awaiting manual limit processing."}
          </p>
          <Link to="/portfolio">View holdings, transactions and orders</Link>
        </section>
      )}
    </div>
  );
}
