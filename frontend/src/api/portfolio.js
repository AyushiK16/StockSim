import client from './client.js';

export async function getPortfolio() {
  const response = await client.get('/portfolio');
  return response.data;
}
