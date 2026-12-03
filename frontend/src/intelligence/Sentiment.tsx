import { useEffect, useState } from 'react';
import {
  CartesianGrid, ComposedChart, Legend, Line, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts';
import api from '../api/api';
import { TICKERS } from './types';
import type { PricePoint, SentimentHistory, SentimentSummary, StockHistory } from './types';
import './intelligence.css';

interface ChartRow {
  date: string;
  sentiment: number | null;
  price: number | null;
}

// Merge daily sentiment with daily prices, keeping prices only inside the news date range.
function buildRows(history: SentimentHistory, prices: PricePoint[]): ChartRow[] {
  const sentimentByDate = new Map(history.points.map((p) => [p.date, p.average_score]));
  const priceByDate = new Map(prices.map((p) => [p.timestamp.slice(0, 10), p.price]));
  const dates = [...sentimentByDate.keys()].sort();
  if (dates.length === 0) return [];
  const first = dates[0];
  const last = dates[dates.length - 1];

  const allDates = new Set(dates);
  for (const day of priceByDate.keys()) {
    if (day >= first && day <= last) allDates.add(day);
  }
  return [...allDates].sort().map((date) => ({
    date,
    sentiment: sentimentByDate.get(date) ?? null,
    price: priceByDate.get(date) ?? null,
  }));
}

export default function Sentiment() {
  const [ticker, setTicker] = useState(TICKERS[0]);
  const [summary, setSummary] = useState<SentimentSummary | null>(null);
  const [rows, setRows] = useState<ChartRow[]>([]);
  const [priceSources, setPriceSources] = useState<string[]>([]);
  const [pricesMissing, setPricesMissing] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    async function load() {
      setLoading(true);
      setError('');
      try {
        const [summaryResponse, historyResponse] = await Promise.all([
          api.get<SentimentSummary>(`/sentiment/${ticker}`),
          api.get<SentimentHistory>(`/sentiment/${ticker}/history`),
        ]);

        let prices: PricePoint[] = [];
        try {
          const priceResponse = await api.get<StockHistory>(`/stocks/${ticker}/history`);
          prices = priceResponse.data.points;
        } catch {
          prices = []; // The page still works without prices.
        }

        if (cancelled) return;
        setSummary(summaryResponse.data);
        setRows(buildRows(historyResponse.data, prices));
        setPricesMissing(prices.length === 0);
        setPriceSources([...new Set(prices.map((point) => point.data_source))]);
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Could not load sentiment.');
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, [ticker]);

  return (
    <div className="intel-page">
      <h1>Sentiment Analysis</h1>
      <p className="intel-note">
        Sentiment describes the tone of news text. It is not a prediction of future prices, and
        a chart showing both lines together does not show that one causes the other.
      </p>

      <div className="intel-filters">
        <select value={ticker} onChange={(e) => setTicker(e.target.value)} aria-label="Ticker">
          {TICKERS.map((t) => (
            <option key={t} value={t}>{t}</option>
          ))}
        </select>
      </div>

      {loading && <p className="intel-status">Loading sentiment...</p>}
      {error && <p className="intel-status intel-error" role="alert">{error}</p>}

      {!loading && !error && summary && (
        <>
          {summary.article_count === 0 ? (
            <p className="intel-status">No news is available for {summary.ticker}.</p>
          ) : (
            <div className="intel-summary">
              <div className="intel-card">
                <div className="intel-meta">Overall sentiment</div>
                <span className={`intel-badge intel-${summary.overall_sentiment}`}>
                  {summary.overall_sentiment}
                </span>
                <p>Average score: {summary.average_score.toFixed(2)} (range -1 to +1)</p>
                <p>{summary.article_count} articles</p>
              </div>
              <div className="intel-card">
                <div className="intel-meta">Article mix</div>
                <p className="intel-positive-text">Positive: {summary.positive_count}</p>
                <p className="intel-negative-text">Negative: {summary.negative_count}</p>
                <p>Neutral: {summary.neutral_count}</p>
              </div>
              <div className="intel-card">
                <div className="intel-meta">Method</div>
                <p>{summary.method}</p>
                {summary.is_sample && <span className="intel-sample">Sample data</span>}
              </div>
            </div>
          )}

          {rows.length > 0 && (
            <div className="intel-chart">
              <h2>Sentiment vs price</h2>
              <ResponsiveContainer width="100%" height={340}>
                <ComposedChart data={rows} margin={{ top: 10, right: 20, bottom: 10, left: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                  <XAxis dataKey="date" />
                  <YAxis yAxisId="left" domain={[-1, 1]} />
                  <YAxis yAxisId="right" orientation="right" domain={['auto', 'auto']} />
                  <Tooltip />
                  <Legend />
                  <Line
                    yAxisId="left"
                    type="monotone"
                    dataKey="sentiment"
                    name="Average sentiment"
                    stroke="#2563eb"
                    connectNulls
                  />
                  <Line
                    yAxisId="right"
                    type="monotone"
                    dataKey="price"
                    name="Price"
                    stroke="#d97706"
                    dot={false}
                    connectNulls
                  />
                </ComposedChart>
              </ResponsiveContainer>
              <p className="intel-meta">
                {pricesMissing
                  ? 'Price history could not be loaded, so only sentiment is shown.'
                  : `Price sources: ${priceSources.join(', ')}. ${
                      priceSources.every((source) => source === 'sample' || source === 'simulated')
                        ? 'These are artificial educational prices, not real market data.'
                        : 'Stored market price observations; source labels do not imply real-time delivery.'
                    }`}
              </p>
            </div>
          )}

          <p className="intel-note">{summary.disclaimer}</p>
        </>
      )}
    </div>
  );
}