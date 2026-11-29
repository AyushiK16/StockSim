import client from "./api";

export interface OrderRequest {
  ticker: string;
  transaction_type: "BUY" | "SELL";
  quantity: number;
  order_type: "MARKET" | "LIMIT";
  limit_price?: number;
}
export interface OrderResponse extends Omit<OrderRequest, "limit_price"> {
  id: number;
  limit_price: number | null;
  status: "OPEN" | "FILLED" | "CANCELLED";
  filled_price: number | null;
  transaction_id: number | null;
  created_at: string;
  filled_at: string | null;
}
export async function getOrders() {
  return (await client.get<OrderResponse[]>("/trade/orders")).data;
}
export async function placeOrder(order: OrderRequest) {
  return (await client.post<OrderResponse>("/trade/orders", order)).data;
}
export async function cancelOrder(id: number) {
  return (await client.post<OrderResponse>(`/trade/orders/${id}/cancel`)).data;
}
export async function processOrders() {
  return (
    await client.post<{ filled_order_ids: number[]; notices: string[] }>(
      "/trade/orders/process",
    )
  ).data;
}
