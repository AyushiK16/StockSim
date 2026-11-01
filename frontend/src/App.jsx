import { NavLink, Navigate, Route, Routes } from 'react-router-dom';
import StocksPage from './pages/StocksPage.jsx';
import TradePage from './pages/TradePage.jsx';
import PortfolioPage from './pages/PortfolioPage.jsx';
import './App.css';

export default function App() {
  return (
    <>
      <a className="skip-link" href="#main-content">Skip to content</a>
      <header className="app-header">
        <div className="app-header__inner">
          <NavLink className="app-brand" to="/stocks">StockSim</NavLink>
          <nav className="app-nav" aria-label="Main navigation">
            <NavLink to="/stocks">Stocks</NavLink>
            <NavLink to="/trade">Trade</NavLink>
            <NavLink to="/portfolio">Portfolio</NavLink>
          </nav>
        </div>
      </header>
      <main id="main-content" className="app-main" tabIndex={-1}>
        <Routes>
          <Route path="/" element={<Navigate to="/stocks" replace />} />
          <Route path="/stocks" element={<StocksPage />} />
          <Route path="/trade" element={<TradePage />} />
          <Route path="/portfolio" element={<PortfolioPage />} />
          <Route path="*" element={<Navigate to="/stocks" replace />} />
        </Routes>
      </main>
    </>
  );
}
