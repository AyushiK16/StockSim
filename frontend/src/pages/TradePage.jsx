import { useSearchParams } from 'react-router-dom';
import './TradePage.css';

export default function TradePage() {
  const [searchParams] = useSearchParams();
  const symbol = searchParams.get('symbol')?.trim().toUpperCase();

  return (
    <section className="trade-page" aria-labelledby="trade-heading">
      <h1 id="trade-heading">Trade</h1>
      <p>coming soon</p>
      {symbol && <p>Selected symbol: {symbol}</p>}
    </section>
  );
}
