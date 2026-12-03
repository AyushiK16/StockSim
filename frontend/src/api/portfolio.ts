import client from "./api";
import type { DataSource, StockResponse } from "./stocks";

export interface HoldingResponse {
  stock_id: number;
  ticker: string;
  name: string;
  sector: string;
  quantity: number;
  average_price: number;
  current_price: number;
  previous_close: number;
  invested_value: number;
  current_value: number;
  profit_loss: number;
  currency: string;
  data_source: DataSource;
  reserved_quantity: number;
  available_quantity: number;
}
export interface PortfolioResponse {
  cash_balance: number;
  currency: string;
  reserved_cash: number;
  available_cash: number;
  invested_value: number;
  current_value: number;
  total_value: number;
  realized_profit_loss: number;
  unrealized_profit_loss: number;
  total_profit_loss: number;
  profit_loss_percentage: number;
  holdings: HoldingResponse[];
}
export interface Transaction {
  id: number;
  ticker: string;
  transaction_type: "BUY" | "SELL";
  quantity: number;
  price: number;
  total_amount: number;
  timestamp: string;
  realized_profit_loss: number | null;
}
export interface PortfolioHistory {
  currency: string;
  points: {
    timestamp: string;
    cash_balance: number;
    holdings_value: number;
    total_value: number;
    data_sources: DataSource[];
  }[];
}
export async function getPortfolio() {
  return (await client.get<PortfolioResponse>("/portfolio")).data;
}
export async function getTransactions() {
  return (await client.get<Transaction[]>("/portfolio/transactions")).data;
}
export async function getPortfolioHistory() {
  return (await client.get<PortfolioHistory>("/portfolio/history")).data;
}
export async function getWatchlist() {
  return (await client.get<StockResponse[]>("/portfolio/watchlist")).data;
}
export async function addWatchlist(ticker: string) {
  return (await client.post<StockResponse>("/portfolio/watchlist", { ticker }))
    .data;
}
export async function removeWatchlist(ticker: string) {
  await client.delete(`/portfolio/watchlist/${encodeURIComponent(ticker)}`);
}
