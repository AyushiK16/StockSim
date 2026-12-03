import { useState } from "react";
import type { PortfolioResponse } from "../api/portfolio";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { advanceMarket, type StockResponse } from "../api/stocks";
import { processOrders } from "../api/trading";

export function money(value: number, currency = "USD") {
  return new Intl.NumberFormat("en-US", { style: "currency", currency }).format(
    value,
  );
}
export function dateTime(value: string | null) {
  return value ? new Date(value).toLocaleString() : "Time unavailable";
}
export function errorMessage(error: unknown) {
  return error instanceof Error
    ? error.message
    : "Request failed. Please try again.";
}
export function QuoteDetails({ stock }: { stock: StockResponse }) {
  return (
    <div className="quote-details">
      <p>
        <strong>{money(stock.current_price, stock.currency)}</strong> ·{" "}
        {stock.exchange} · {stock.currency}
      </p>
      <p>
        Change from previous close:{" "}
        {money(stock.current_price - stock.previous_close, stock.currency)}
      </p>
      <p className="muted">
        Source: {stock.data_source} · As of: {dateTime(stock.as_of)}
      </p>
      {stock.notice && <p className="notice">{stock.notice}</p>}
      {!stock.can_trade && (
        <p className="error">
          Quote is unavailable for execution. Trading is disabled for this
          quote.
        </p>
      )}
    </div>
  );
}
export function ValueChart({
  points,
  valueKey,
  currency,
}: {
  points: { timestamp: string; [key: string]: unknown }[];
  valueKey: string;
  currency: string;
}) {
  if (!points.length)
    return <p className="empty">No recorded observations yet.</p>;
  return (
    <>
      <div
        className="chart"
        role="img"
        aria-label={`${valueKey === "price" ? "Stock price" : "Account value"} over recorded time in ${currency}`}
      >
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={points}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis
              dataKey="timestamp"
              tickFormatter={(value: string) =>
                new Date(value).toLocaleDateString()
              }
              minTickGap={45}
            />
            <YAxis
              width={85}
              domain={["auto", "auto"]}
              tickFormatter={(value: number) => money(value, currency)}
            />
            <Tooltip labelFormatter={(label) => dateTime(String(label))} />
            <Line
              type="linear"
              dataKey={valueKey}
              stroke="#145aaa"
              strokeWidth={2}
              dot={points.length < 20}
              isAnimationActive={false}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <details>
        <summary>View chart observations</summary>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Time</th>
                <th>Value</th>
                <th>Source</th>
              </tr>
            </thead>
            <tbody>
              {points.map((point, index) => (
                <tr key={`${point.timestamp}-${index}`}>
                  <td>{dateTime(point.timestamp)}</td>
                  <td>{money(Number(point[valueKey]), currency)}</td>
                  <td>
                    {String(
                      point.data_source ??
                        (Array.isArray(point.data_sources)
                          ? point.data_sources.join(", ")
                          : "See chart description"),
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </>
  );
}
export function MarketControls({
  onRefresh,
}: {
  onRefresh: () => void | Promise<void>;
}) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  async function refresh(advance: boolean) {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      let marketMessage = "";
      if (advance) marketMessage = (await advanceMarket()).message;
      const result = await processOrders();
      setMessage(
        [
          marketMessage,
          `${result.filled_order_ids.length} pending order(s) filled.`,
          ...result.notices,
        ]
          .filter(Boolean)
          .join(" "),
      );
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      await onRefresh();
      setBusy(false);
    }
  }
  return (
    <section className="panel">
      <div className="actions">
        <button disabled={busy} onClick={() => void refresh(false)}>
          {busy ? "Refreshing…" : "Refresh quotes & check limits"}
        </button>
        <button
          className="secondary"
          disabled={busy}
          onClick={() => void refresh(true)}
        >
          Advance demo market & check limits
        </button>
      </div>
      <p className="muted">
        Limits are evaluated only on placement and manual processing here; there
        is no background execution. Advance changes simulated prices only in
        demo market mode.
      </p>
      {message && <p role="status">{message}</p>}
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
    </section>
  );
}
export function AccountSummary({
  portfolio: p,
}: {
  portfolio: PortfolioResponse;
}) {
  return (
    <div className="metrics">
      {[
        ["Account value", p.total_value],
        ["Wallet cash (includes reserved)", p.cash_balance],
        ["Available cash", p.available_cash],
        ["Reserved for limits", p.reserved_cash],
        ["Holdings market value", p.current_value],
        ["Remaining cost basis", p.invested_value],
        ["Realized P&L", p.realized_profit_loss],
        ["Unrealized P&L", p.unrealized_profit_loss],
        ["Total P&L", p.total_profit_loss],
      ].map(([label, value]) => (
        <div className="metric" key={label}>
          <span>{label}</span>
          <strong>{money(Number(value), p.currency)}</strong>
        </div>
      ))}
    </div>
  );
}
