import client from "./api";

export type DataSource =
  "live" | "delayed" | "historical" | "simulated" | "sample";
export interface StockResponse {
  id: number;
  ticker: string;
  name: string;
  sector: string;
  current_price: number;
  previous_close: number;
  currency: string;
  exchange: string;
  data_source: DataSource;
  as_of: string | null;
  notice: string | null;
  can_trade: boolean;
}
export interface StockHistory {
  ticker: string;
  currency: string;
  points: { timestamp: string; price: number; data_source: DataSource }[];
}
const tickerPath = (ticker: string) =>
  encodeURIComponent(ticker.trim().toUpperCase());
export async function getStocks(q = "") {
  return (await client.get<StockResponse[]>("/stocks", { params: { q } })).data;
}
export async function getQuote(ticker: string) {
  return (
    await client.get<StockResponse>(`/stocks/${tickerPath(ticker)}/quote`)
  ).data;
}
export async function getStockHistory(ticker: string) {
  return (
    await client.get<StockHistory>(`/stocks/${tickerPath(ticker)}/history`)
  ).data;
}
export async function advanceMarket() {
  return (await client.post<{ message: string }>("/stocks/advance")).data;
}
