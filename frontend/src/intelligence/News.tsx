import { useEffect, useState } from 'react';
import api from '../api/api';
import { CATEGORIES, SENTIMENTS, TICKERS } from './types';
import type { NewsArticle, SentimentLabel } from './types';
import './intelligence.css';

export default function News() {
  const [ticker, setTicker] = useState('');
  const [category, setCategory] = useState('');
  const [sentiment, setSentiment] = useState<SentimentLabel | ''>('');
  const [search, setSearch] = useState('');
  const [articles, setArticles] = useState<NewsArticle[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    // Wait briefly so typing in the search box doesn't send a request per letter.
    const timer = setTimeout(async () => {
      setLoading(true);
      setError('');
      const params: Record<string, string | number> = { limit: 100 };
      if (ticker) params.ticker = ticker;
      if (category) params.category = category;
      if (sentiment) params.sentiment = sentiment;
      if (search.trim()) params.search = search.trim();
      try {
        const response = await api.get<NewsArticle[]>('/news', { params });
        if (!cancelled) setArticles(response.data);
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Could not load news.');
      } finally {
        if (!cancelled) setLoading(false);
      }
    }, 250);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [ticker, category, sentiment, search]);

  return (
    <div className="intel-page">
      <h1>Market News</h1>
      <p className="intel-note">
        Sentiment labels describe the tone of the text. They do not predict stock prices.
      </p>

      <div className="intel-filters">
        <select value={ticker} onChange={(e) => setTicker(e.target.value)} aria-label="Ticker">
          <option value="">All tickers</option>
          {TICKERS.map((t) => (
            <option key={t} value={t}>{t}</option>
          ))}
        </select>
        <select value={category} onChange={(e) => setCategory(e.target.value)} aria-label="Category">
          <option value="">All categories</option>
          {CATEGORIES.map((c) => (
            <option key={c} value={c}>{c}</option>
          ))}
        </select>
        <select
          value={sentiment}
          onChange={(e) => setSentiment(e.target.value as SentimentLabel | '')}
          aria-label="Sentiment"
        >
          <option value="">Any sentiment</option>
          {SENTIMENTS.map((s) => (
            <option key={s} value={s}>{s}</option>
          ))}
        </select>
        <input
          type="search"
          placeholder="Search headlines..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          aria-label="Search news"
        />
      </div>

      {loading && <p className="intel-status">Loading news...</p>}
      {error && <p className="intel-status intel-error" role="alert">{error}</p>}
      {!loading && !error && articles.length === 0 && (
        <p className="intel-status">No articles match these filters.</p>
      )}

      <ul className="intel-list">
        {articles.map((article) => (
          <li key={article.id} className="intel-card">
            <div className="intel-card-top">
              <span className="intel-ticker">{article.ticker}</span>
              <span className={`intel-badge intel-${article.sentiment}`}>
                {article.sentiment} ({article.sentiment_score.toFixed(2)})
              </span>
            </div>
            <h3>{article.headline}</h3>
            <p>{article.summary}</p>
            <div className="intel-meta">
              {article.source} · {article.category} ·{' '}
              {new Date(article.published_at).toLocaleDateString()}
              {article.is_sample && <span className="intel-sample">Sample data</span>}
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}