import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import client from '../api/api';
import { errorMessage } from '../trading/shared';
import type {
  PortfolioAnalytics,
  RiskAnalysis,
  ScenarioRequest,
  ScenarioResult,
  ScenarioType,
  SectorAllocation,
  SectorResponse,
} from './types';
import './analytics.css';

const moneyFormatter = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'USD',
  minimumFractionDigits: 2,
});

function formatMoney(value: number | null | undefined) {
  return moneyFormatter.format(value ?? 0);
}

export default function RiskDashboard() {
  const [portfolio, setPortfolio] = useState<PortfolioAnalytics | null>(null);
  const [sectors, setSectors] = useState<SectorAllocation[]>([]);
  const [risk, setRisk] = useState<RiskAnalysis | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  // Scenario Simulator State
  const [scenarioType, setScenarioType] = useState<ScenarioType>('market_drop');
  const [shockPct, setShockPct] = useState('-10');
  const [targetTicker, setTargetTicker] = useState('');
  const [targetSector, setTargetSector] = useState('');
  const [simResult, setSimResult] = useState<ScenarioResult | null>(null);
  const [simLoading, setSimLoading] = useState(false);

  useEffect(() => {
    let active = true;
    async function loadAnalytics() {
      setLoading(true);
      setError('');
      try {
        const [portRes, secRes, riskRes] = await Promise.all([
          client.get<PortfolioAnalytics>('/analytics/portfolio'),
          client.get<SectorResponse>('/analytics/sectors'),
          client.get<RiskAnalysis>('/analytics/risk'),
        ]);
        if (!active) return;

        setPortfolio(portRes.data);
        const secList = secRes.data.sectors;
        setSectors(secList);
        setRisk(riskRes.data);

        const holdings = portRes.data.holdings;
        if (holdings.length > 0) setTargetTicker(holdings[0].ticker);
        if (secList.length > 0) setTargetSector(secList[0].sector);
      } catch (err: unknown) {
        if (active) setError(errorMessage(err));
      } finally {
        if (active) setLoading(false);
      }
    }
    loadAnalytics();
    return () => {
      active = false;
    };
  }, []);

  async function handleRunScenario(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setSimLoading(true);
    setSimResult(null);
    setError('');
    try {
      const payload: ScenarioRequest = {
        scenario_type: scenarioType,
        shock_pct: Number(shockPct),
        target_ticker: scenarioType === 'single_stock_drop' ? targetTicker : null,
        target_sector:
          scenarioType === 'sector_drop' || scenarioType === 'correlated_drop'
            ? targetSector
            : null,
      };
      const res = await client.post<ScenarioResult>('/analytics/scenarios', payload);
      setSimResult(res.data);
    } catch (err: unknown) {
      setError(errorMessage(err));
    } finally {
      setSimLoading(false);
    }
  }

  if (loading) {
    return <div className="analytics-page"><p>Loading Portfolio Analytics & Risk Dashboard...</p></div>;
  }
  if (!portfolio || !risk) {
    return (
      <div className="analytics-page">
        <h1>Portfolio Analytics &amp; Risk Dashboard</h1>
        <div className="analytics-error" role="alert">{error || 'Portfolio analytics are unavailable.'}</div>
      </div>
    );
  }

  const holdings = portfolio?.holdings || [];
  const pnl = portfolio?.total_profit_loss ?? 0;
  const needsTicker = scenarioType === 'single_stock_drop';
  const needsSector = scenarioType === 'sector_drop' || scenarioType === 'correlated_drop';
  const missingTarget = (needsTicker && !targetTicker) || (needsSector && !targetSector);

  return (
    <div className="analytics-page">
      <div className="analytics-header">
        <div>
          <h1>Portfolio Analytics & Risk Dashboard</h1>
          <p className="analytics-subtitle">
            Concentration diagnostics, sector exposure, statistical risk checks, and hypothetical stress testing.
          </p>
        </div>
        <span className="analytics-badge analytics-badge--warn">
          Data Provenance: {portfolio?.data_source || 'Unavailable'}
        </span>
      </div>

      {error && <div className="analytics-error" role="alert">{error}</div>}

      {/* Top KPI Summary Cards */}
      <div className="analytics-grid-4">
        <div className="analytics-card">
          <div className="analytics-kpi-label">Total Portfolio Value</div>
          <div className="analytics-kpi-value">{formatMoney(portfolio?.total_value)}</div>
          <div className="analytics-muted">Cash + Current Equities</div>
        </div>

        <div className="analytics-card">
          <div className="analytics-kpi-label">Cash Balance vs. Invested</div>
          <div className="analytics-kpi-value">{formatMoney(portfolio?.cash_balance)}</div>
          <div className="analytics-muted">Cost basis: {formatMoney(portfolio?.invested_value)}</div>
        </div>

        <div className="analytics-card">
          <div className="analytics-kpi-label">Unrealised Profit / Loss</div>
          <div
            className={`analytics-kpi-value ${
              pnl >= 0 ? 'analytics-text-gain' : 'analytics-text-loss'
            }`}
          >
            {pnl >= 0 ? '+' : ''}
            {formatMoney(pnl)} ({Number(portfolio?.profit_loss_percentage || 0).toFixed(2)}%)
          </div>
          <div className="analytics-muted">Remaining holdings vs. cost basis</div>
        </div>

        <div className="analytics-card">
          <div className="analytics-kpi-label">Diversification & Risk Level</div>
          <div className="analytics-kpi-value">{portfolio?.diversification_score ?? 0} / 100</div>
          <div className="analytics-muted">Risk Rating: {portfolio?.risk_level || 'N/A'}</div>
        </div>
      </div>

      {/* Asset & Sector Allocation Breakdown */}
      <div className="analytics-grid-2">
        <section className="analytics-card">
          <h2>Asset Allocation</h2>
          {(portfolio?.asset_allocation || []).map((item) => (
            <div key={item.asset_class} style={{ marginBottom: '0.85rem' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <strong>{item.asset_class}</strong>
                <span>
                  {formatMoney(item.value)} ({item.percentage}%)
                </span>
              </div>
              <div className="analytics-bar-track">
                <div
                  className="analytics-bar-fill"
                  style={{ width: `${Math.min(100, item.percentage)}%` }}
                />
              </div>
            </div>
          ))}
        </section>

        <section className="analytics-card">
          <h2>Sector Exposure</h2>
          {sectors.length === 0 ? (
            <p className="analytics-muted">
              No equity positions held yet. Buy stocks on the Trade page to view sector distribution.
            </p>
          ) : (
            sectors.map((sec) => (
              <div key={sec.sector} style={{ marginBottom: '0.85rem' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <strong>{sec.sector}</strong>
                  <span>
                    {formatMoney(sec.current_value)} ({sec.equity_allocation_pct}% of equities)
                  </span>
                </div>
                <div className="analytics-bar-track">
                  <div
                    className="analytics-bar-fill analytics-bar-fill--gain"
                    style={{ width: `${Math.min(100, sec.equity_allocation_pct)}%` }}
                  />
                </div>
                <div className="analytics-muted" style={{ fontSize: '0.8rem' }}>
                  Tickers: {sec.tickers.join(', ')}
                </div>
              </div>
            ))
          )}
        </section>
      </div>

      {/* Individual Stock Concentration Table */}
      <section className="analytics-card">
        <h2>Individual Stock Concentration</h2>
        {holdings.length === 0 ? (
          <p className="analytics-muted">Your portfolio has zero equity holdings.</p>
        ) : (
          <div className="analytics-table-wrap">
            <table className="analytics-table">
              <thead>
                <tr>
                  <th>Ticker</th>
                  <th>Sector</th>
                  <th>Qty</th>
                  <th>Avg Cost</th>
                  <th>Current Price</th>
                  <th>Current Value</th>
                  <th>Equity Weight</th>
                  <th>Unrealised P&amp;L</th>
                </tr>
              </thead>
              <tbody>
                {holdings.map((h) => (
                  <tr key={h.ticker}>
                    <td><strong>{h.ticker}</strong></td>
                    <td>{h.sector}</td>
                    <td>{h.quantity}</td>
                    <td>{formatMoney(h.average_price)}</td>
                    <td>{formatMoney(h.current_price)}</td>
                    <td>{formatMoney(h.current_value)}</td>
                    <td>{h.equity_weight_pct}%</td>
                    <td className={h.profit_loss >= 0 ? 'analytics-text-gain' : 'analytics-text-loss'}>
                      {h.profit_loss >= 0 ? '+' : ''}
                      {formatMoney(h.profit_loss)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Risk Metrics & Educational Risk Alerts */}
      <div className="analytics-grid-2">
        <section className="analytics-card">
          <h2>Statistical Risk Metrics</h2>
          {risk?.metrics?.insufficient_data_explanation ? (
            <div className="analytics-alert analytics-alert--medium">
              <div className="analytics-alert-title">Insufficient Historical Price Data</div>
              <p>{risk.metrics.insufficient_data_explanation}</p>
            </div>
          ) : (
            <ul>
              <li>
                <strong>Annualized Volatility:</strong> {risk?.metrics?.annualized_volatility_pct}%
              </li>
              <li>
                <strong>Maximum Drawdown:</strong> {risk?.metrics?.max_drawdown_pct}%
              </li>
              <li>
                <strong>Daily VaR (95%):</strong> {risk?.metrics?.value_at_risk_95_pct}%
              </li>
              <li>
                <strong>Observations Used:</strong> {risk?.metrics?.observations_used} ({risk?.metrics?.data_source})
              </li>
            </ul>
          )}
        </section>

        <section className="analytics-card">
          <h2>Educational Risk Alerts</h2>
          {(risk?.alerts || []).map((alert, index) => (
            <div
              key={index}
              className={`analytics-alert ${
                alert.risk_severity === 'high'
                  ? 'analytics-alert--high'
                  : alert.risk_severity === 'medium'
                    ? 'analytics-alert--medium'
                    : ''
              }`}
            >
              <div className="analytics-alert-title">
                <span className="analytics-badge">{alert.risk_severity.toUpperCase()}</span>
                <span>{alert.affected_stock_or_sector}</span>
              </div>
              <p>{alert.explanation}</p>
              <p className="analytics-muted" style={{ marginTop: '0.35rem' }}>
                <strong>Recommendation:</strong> {alert.educational_recommendation}
              </p>
            </div>
          ))}
        </section>
      </div>

      {/* Interactive Hypothetical Scenario Simulator */}
      <section className="analytics-card">
        <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.5rem' }}>
          <h2>Hypothetical Scenario Simulator ("What-If" Stress Test)</h2>
          <span className="analytics-badge analytics-badge--warn">Simulated — Does Not Execute Trades</span>
        </div>

        <form onSubmit={handleRunScenario} className="analytics-form-row" style={{ marginTop: '0.75rem' }}>
          <div className="analytics-field">
            <label htmlFor="scenario-type">Scenario Type</label>
            <select
              id="scenario-type"
              value={scenarioType}
              disabled={simLoading}
              onChange={(e) => {
                const value = e.target.value;
                if (
                  value === 'market_drop' || value === 'single_stock_drop' ||
                  value === 'sector_drop' || value === 'correlated_drop'
                ) {
                  setScenarioType(value);
                  setSimResult(null);
                }
              }}
            >
              <option value="market_drop">Broader Market Decline</option>
              <option value="single_stock_drop">Single Stock Shock</option>
              <option value="sector_drop">Entire Sector Decline</option>
              <option value="correlated_drop">Correlated Holdings Drop Together</option>
            </select>
          </div>

          {scenarioType === 'single_stock_drop' && (
            <div className="analytics-field">
              <label htmlFor="scenario-ticker">Target Stock</label>
              <select
                id="scenario-ticker"
                value={targetTicker}
                required
                disabled={simLoading || holdings.length === 0}
                onChange={(e) => {
                  setTargetTicker(e.target.value);
                  setSimResult(null);
                }}
              >
                {holdings.length === 0 ? (
                  <option value="">No holdings available</option>
                ) : (
                  holdings.map((h) => (
                    <option key={h.ticker} value={h.ticker}>{h.ticker}</option>
                  ))
                )}
              </select>
            </div>
          )}

          {(scenarioType === 'sector_drop' || scenarioType === 'correlated_drop') && (
            <div className="analytics-field">
              <label htmlFor="scenario-sector">Target Sector</label>
              <select
                id="scenario-sector"
                value={targetSector}
                required
                disabled={simLoading || sectors.length === 0}
                onChange={(e) => {
                  setTargetSector(e.target.value);
                  setSimResult(null);
                }}
              >
                {sectors.length === 0 ? (
                  <option value="">No sectors held</option>
                ) : (
                  sectors.map((s) => (
                    <option key={s.sector} value={s.sector}>{s.sector}</option>
                  ))
                )}
              </select>
            </div>
          )}

          <div className="analytics-field">
            <label htmlFor="scenario-shock">Price Shock (%)</label>
            <input
              id="scenario-shock"
              type="number"
              min="-90"
              max="90"
              step="1"
              required
              disabled={simLoading}
              value={shockPct}
              onChange={(e) => {
                setShockPct(e.target.value);
                setSimResult(null);
              }}
            />
          </div>

          <button type="submit" className="analytics-btn" disabled={simLoading || !portfolio || missingTarget}>
            {simLoading ? 'Simulating...' : 'Run Simulation'}
          </button>
        </form>
        {missingTarget && (
          <p className="analytics-muted">Buy an equity holding before running a targeted scenario.</p>
        )}

        {simResult && (
          <div>
            <p className="analytics-muted" style={{ marginBottom: '0.75rem' }}>
              {simResult.disclaimer}
            </p>
            <div className="analytics-grid-4">
              <div className="analytics-card">
                <div className="analytics-kpi-label">Baseline Total Value</div>
                <div className="analytics-kpi-value">{formatMoney(simResult.baseline_total_value)}</div>
              </div>
              <div className="analytics-card">
                <div className="analytics-kpi-label">Simulated Total Value</div>
                <div className="analytics-kpi-value">{formatMoney(simResult.simulated_total_value)}</div>
              </div>
              <div className="analytics-card">
                <div className="analytics-kpi-label">Projected Value Impact</div>
                <div
                  className={`analytics-kpi-value ${
                    simResult.portfolio_value_change >= 0
                      ? 'analytics-text-gain'
                      : 'analytics-text-loss'
                  }`}
                >
                  {simResult.portfolio_value_change >= 0 ? '+' : ''}
                  {formatMoney(simResult.portfolio_value_change)} ({simResult.portfolio_value_change_pct}%)
                </div>
              </div>
            </div>
          </div>
        )}
      </section>
    </div>
  );
}