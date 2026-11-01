import client from './client.js';

export async function getQuote(symbol) {
  const normalizedSymbol = symbol.trim().toUpperCase();
  const response = await client.get(`/stocks/${encodeURIComponent(normalizedSymbol)}/quote`);
  return response.data;
}
