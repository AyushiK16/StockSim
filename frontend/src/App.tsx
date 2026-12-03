import { NavLink, Navigate, Route, Routes } from "react-router-dom";
import Dashboard from "./trading/Dashboard";
import StocksPage from "./trading/StocksPage";
import TradePage from "./trading/TradePage";
import PortfolioPage from "./trading/PortfolioPage";
import RiskDashboard from "./analytics/RiskDashboard";
import LearningHub from "./analytics/LearningHub";
import News from "./intelligence/News";
import Sentiment from "./intelligence/Sentiment";
import "./App.css";
import "./trading/trading.css";

export default function App() {
  return (
    <>
      <a className="skip-link" href="#main-content">
        Skip to content
      </a>
      <header className="app-header">
        <div className="app-header__inner">
          <NavLink className="app-brand" to="/dashboard">
            StockSim <span className="demo-badge">Demo</span>
          </NavLink>
          <nav className="app-nav" aria-label="Main navigation" style={{ display: "flex", flexWrap: "wrap" }}>
            <NavLink to="/dashboard">Dashboard</NavLink>
            <NavLink to="/stocks">Stocks</NavLink>
            <NavLink to="/trade">Trade</NavLink>
            <NavLink to="/portfolio">Portfolio</NavLink>
            <NavLink to="/analytics">Analytics</NavLink>
            <NavLink to="/learning">Learning</NavLink>
            <NavLink to="/news">News</NavLink>
            <NavLink to="/sentiment">Sentiment</NavLink>
          </nav>
        </div>
      </header>
      <div className="simulation-banner">
        Educational simulation · Virtual USD account · Sources labelled per quote
        · No real-money trading
      </div>
      <main id="main-content" className="app-main" tabIndex={-1}>
        <Routes>
          <Route path="/" element={<Navigate to="/dashboard" replace />} />
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/stocks" element={<StocksPage />} />
          <Route path="/trade" element={<TradePage />} />
          <Route path="/portfolio" element={<PortfolioPage />} />
          <Route path="/analytics" element={<RiskDashboard />} />
          <Route path="/learning" element={<LearningHub />} />
          <Route path="/news" element={<News />} />
          <Route path="/sentiment" element={<Sentiment />} />
          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Routes>
      </main>
      <footer className="app-footer">
        <p>
          Trading practice only. Price labels identify sample, simulated,
          historical or provider data; no investment advice.
        </p>
      </footer>
    </>
  );
}
