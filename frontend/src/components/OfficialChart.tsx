import { useState } from 'react';
import { displaySymbol } from '@/lib/marketSymbols';
import type { Interval } from '@/types/chart';
import styles from './ChartWorkspace.module.css';

const periods: Record<Interval, string> = {
  '1m': '1', '5m': '5', '15m': '15', '30m': '30', '1h': '60', '1d': 'D', '1wk': 'W', '1mo': 'M',
};

export function tradingViewSymbol(symbol: string) {
  if (symbol === 'GC=F') return 'OANDA:XAUUSD';
  if (symbol === 'BNB-USD') return 'BINANCE:BNBUSDT';
  if (symbol.endsWith('-USD')) return 'COINBASE:' + displaySymbol(symbol) + 'USD';
  return 'NSE:' + displaySymbol(symbol).replace(/-/g, '_');
}

export function tradingViewUrl(symbol: string, interval: Interval) {
  const params = new URLSearchParams({ symbol: tradingViewSymbol(symbol), interval: periods[interval] });
  return 'https://www.tradingview.com/chart/?' + params.toString();
}

export default function OfficialChart({ symbol, interval }: { symbol: string; interval: Interval }) {
  const [attempt, retry] = useState(0);
  const config = {
    autosize: true, width: '100%', height: '100%', symbol: tradingViewSymbol(symbol), interval: periods[interval],
    timezone: 'Asia/Kolkata', theme: 'dark', style: '1',
    utm_source: location.hostname, utm_medium: 'widget_new', utm_campaign: 'advanced-chart',
    hide_side_toolbar: false, hide_top_toolbar: true, allow_symbol_change: false, withdateranges: false, save_image: true,
  };

  // Use the Advanced Chart widget's cross-origin frame directly. The embed
  // needs its own origin for cookies but must not run in the app's origin.
  const src = 'https://www.tradingview-widget.com/embed-widget/advanced-chart/?locale=en#'
    + encodeURIComponent(JSON.stringify(config));

  return (
    <div className={styles.official}>
      <iframe key={symbol + interval + attempt} title="TradingView Advanced Chart" src={src}
        referrerPolicy="origin" allowFullScreen />
      <div className={styles.status}>
        <a href={tradingViewUrl(symbol, interval)} rel="noopener nofollow noreferrer" target="_blank">
          {config.symbol} on TradingView
        </a>
        {symbol === 'GC=F' && <span>Spot gold. In-app prices and forecasts use GC=F futures.</span>}
        {symbol === 'BNB-USD' && <span>BNB/USDT. In-app prices and forecasts use BNB/USD.</span>}
        <button type="button" onClick={() => retry(attempt + 1)}>Reload</button>
      </div>
    </div>
  );
}
