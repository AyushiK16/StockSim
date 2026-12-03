export type SentimentLabel = 'positive' | 'negative' | 'neutral';

export interface NewsArticle {
  id: number;
  ticker: string;
  headline: string;
  summary: string;
  source: string;
  published_at: string;
  category: string;
  sentiment: SentimentLabel;
  sentiment_score: number;
  is_sample: boolean;
}

export interface SentimentSummary {
  ticker: string;
  article_count: number;
  average_score: number;
  overall_sentiment: SentimentLabel;
  positive_count: number;
  negative_count: number;
  neutral_count: number;
  method: string;
  is_sample: boolean;
  disclaimer: string;
}

export interface SentimentPoint {
  date: string;
  average_score: number;
  article_count: number;
}

export interface SentimentHistory {
  ticker: string;
  points: SentimentPoint[];
  prices_available: boolean;
  method: string;
  is_sample: boolean;
  disclaimer: string;
  note: string;
}

export interface PricePoint {
  timestamp: string;
  price: number;
  data_source: string;
}

export interface StockHistory {
  ticker: string;
  currency: string;
  points: PricePoint[];
}

// The shared sample catalogue (data/stocks.json).
export const TICKERS = ['AAPL', 'MSFT', 'GOOGL', 'AMZN', 'TSLA', 'NVDA', 'META', 'NFLX'];
export const CATEGORIES = ['Earnings', 'Company News', 'Market News', 'Economy'];
export const SENTIMENTS: SentimentLabel[] = ['positive', 'negative', 'neutral'];