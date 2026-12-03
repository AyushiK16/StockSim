import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  getPortfolio,
  getPortfolioHistory,
  getTransactions,
  type PortfolioHistory,
  type PortfolioResponse,
  type Transaction,
} from "../api/portfolio";
import { cancelOrder, getOrders, type OrderResponse } from "../api/trading";
import {
  AccountSummary,
  dateTime,
  errorMessage,
  MarketControls,
  money,
  ValueChart,
} from "./shared";

export default function PortfolioPage() {
  const [portfolio, setPortfolio] = useState<PortfolioResponse | null>(null);
  const [history, setHistory] = useState<PortfolioHistory | null>(null);
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [orders, setOrders] = useState<OrderResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function load() {
    setLoading(true);
    setError("");
    try {
      const [account, observations, trades, tickets] = await Promise.all([
        getPortfolio(),
        getPortfolioHistory(),
        getTransactions(),
        getOrders(),
      ]);
      setPortfolio(account);
      setHistory(observations);
      setTransactions(trades);
      setOrders(tickets);
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setLoading(false);
    }
  }
  useEffect(() => {
    void load();
  }, []);
  async function cancel(id: number) {
    setBusy(true);
    setError("");
    try {
      await cancelOrder(id);
      await load();
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setBusy(false);
    }
  }
  const currency = portfolio?.currency ?? "USD";
  return (
    <div className="page-stack">
      <div>
        <h1>Your portfolio</h1>
        <p>
          Simulated wallet, holdings, reservations and recorded account
          activity.
        </p>
      </div>
      <MarketControls onRefresh={load} />
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {loading && <p role="status">Loading account…</p>}
      {!loading && !portfolio && (
        <button onClick={() => void load()}>Retry account loading</button>
      )}
      {portfolio && (
        <>
          <AccountSummary portfolio={portfolio} />
          <p className="muted">
            Account value = wallet cash (including reserved cash) + current
            holdings value. Holding return:{" "}
            {portfolio.profit_loss_percentage.toFixed(2)}% (unrealized P&L /
            remaining cost basis), not an account return.
          </p>
          <section className="panel">
            <h2>Holdings & allocation</h2>
            {portfolio.holdings.length ? (
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Stock</th>
                      <th>Owned</th>
                      <th>Available / reserved</th>
                      <th>Average cost</th>
                      <th>Current price</th>
                      <th>Market value</th>
                      <th>Unrealized P&L</th>
                      <th>Holding weight</th>
                      <th>Source</th>
                      <th>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {portfolio.holdings.map((holding) => (
                      <tr key={holding.stock_id}>
                        <th scope="row">
                          {holding.ticker}
                          <small>{holding.name}</small>
                        </th>
                        <td>{holding.quantity}</td>
                        <td>
                          {holding.available_quantity} /{" "}
                          {holding.reserved_quantity}
                        </td>
                        <td>
                          {money(holding.average_price, holding.currency)}
                        </td>
                        <td>
                          {money(holding.current_price, holding.currency)}
                        </td>
                        <td>
                          {money(holding.current_value, holding.currency)}
                        </td>
                        <td
                          className={holding.profit_loss < 0 ? "loss" : "gain"}
                        >
                          {money(holding.profit_loss, holding.currency)}
                        </td>
                        <td>
                          {portfolio.current_value > 0
                            ? (
                                (holding.current_value /
                                  portfolio.current_value) *
                                100
                              ).toFixed(1)
                            : "0"}
                          %
                        </td>
                        <td>{holding.data_source}</td>
                        <td>
                          <Link
                            to={`/trade?ticker=${encodeURIComponent(holding.ticker)}`}
                          >
                            Buy / sell
                          </Link>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="empty">
                You do not own any shares.{" "}
                <Link to="/stocks">Find your first stock</Link>.
              </p>
            )}
            <p className="muted">
              Weights show each position’s share of invested market value,
              excluding cash. This is an allocation view, not a risk score.
            </p>
          </section>
        </>
      )}
      {history && (
        <section className="panel">
          <h2>Recorded account performance</h2>
          <p className="muted">
            Actual account observations recorded on trades and manual
            refresh/process actions. This is account history, not a backtest: no
            hypothetical returns, invented pre-purchase history, or
            reconstructed past holdings. Valuations use quotes with the sources
            recorded below.
          </p>
          <ValueChart
            points={history.points}
            valueKey="total_value"
            currency={history.currency}
          />
        </section>
      )}
      <section className="panel">
        <h2>Orders & pending limits</h2>
        <p className="muted">
          Cancel an OPEN order to release its cash or shares. Filled and
          cancelled orders remain in your history.
        </p>
        {orders.length ? (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Order / created</th>
                  <th>Stock</th>
                  <th>Side / type</th>
                  <th>Quantity</th>
                  <th>Limit</th>
                  <th>Status</th>
                  <th>Filled price / time</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {orders.map((order) => (
                  <tr key={order.id}>
                    <td>
                      #{order.id}
                      <small>{dateTime(order.created_at)}</small>
                    </td>
                    <td>{order.ticker}</td>
                    <td>
                      {order.transaction_type} / {order.order_type}
                    </td>
                    <td>{order.quantity}</td>
                    <td>
                      {order.limit_price === null
                        ? "—"
                        : money(order.limit_price, currency)}
                    </td>
                    <td>{order.status}</td>
                    <td>
                      {order.filled_price === null
                        ? "—"
                        : money(order.filled_price, currency)}
                      <small>
                        {order.filled_at ? dateTime(order.filled_at) : ""}
                      </small>
                    </td>
                    <td>
                      {order.status === "OPEN" ? (
                        <button
                          className="secondary"
                          disabled={busy}
                          onClick={() => void cancel(order.id)}
                        >
                          Cancel #{order.id}
                        </button>
                      ) : (
                        "—"
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="empty">No orders recorded.</p>
        )}
      </section>
      <section className="panel">
        <h2>Transaction history</h2>
        {transactions.length ? (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Time / ID</th>
                  <th>Stock</th>
                  <th>Action</th>
                  <th>Shares</th>
                  <th>Execution price</th>
                  <th>Total</th>
                  <th>Realized P&L</th>
                </tr>
              </thead>
              <tbody>
                {transactions.map((transaction) => (
                  <tr key={transaction.id}>
                    <td>
                      {dateTime(transaction.timestamp)}
                      <small>#{transaction.id}</small>
                    </td>
                    <td>{transaction.ticker}</td>
                    <td>{transaction.transaction_type}</td>
                    <td>{transaction.quantity}</td>
                    <td>{money(transaction.price, currency)}</td>
                    <td>{money(transaction.total_amount, currency)}</td>
                    <td>
                      {transaction.realized_profit_loss === null
                        ? "—"
                        : money(transaction.realized_profit_loss, currency)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="empty">
            No executions yet. Pending orders appear above, not as transactions.
          </p>
        )}
      </section>
    </div>
  );
}
