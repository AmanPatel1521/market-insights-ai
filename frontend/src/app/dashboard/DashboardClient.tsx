'use client';
import { useMemo, useState, useEffect } from 'react';
import { useStockWS } from '@/contexts/StockWSContext';
import { TradingViewChart, ChartMarker } from '@/components/TradingViewChart';
import { ThemeProvider, CssBaseline } from '@mui/material';
import theme from '@/components/theme';
import Sidebar from './components/Sidebar';
import TopBar from './components/TopBar';
import SignalsTable from './components/SignalsTable';
import RightPanel from './components/RightPanel';
import { Time } from 'lightweight-charts';

export interface Stock {
  symbol: string; name: string; price: number | null; change: number | null;
  prediction: string; predicted_price?: number | null; predicted_date?: string;
  predicted_change_pct?: number | null; news_sentiment?: number | null; news_matches?: number | null;
}
export interface HistoricalPoint {
  date: string; open: number; high: number; low: number; close: number;
  volume: number; rsi?: number; macd?: number; macd_signal?: number;
  sma20?: number; sma50?: number; sma200?: number; ema12?: number; ema26?: number;
  bb_upper?: number; bb_lower?: number; bb_middle?: number;
}
export interface StockDetail extends Stock { historical_data: HistoricalPoint[]; }

const API = process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000';

function pickDefaultStock(stocks: Stock[]) {
  return stocks.find(s => s.prediction === 'Strong Buy') || stocks[0] || null;
}

function uniqueNseStocks(input: Stock[]) {
  const unique = new Map<string, Stock>();
  input.forEach(stock => {
    const symbol = stock.symbol.toUpperCase();
    if (!symbol.endsWith('.NS')) return;
    unique.set(symbol.replace(/\.NS$/, ''), { ...stock, symbol });
  });
  return Array.from(unique.values());
}

function safeNumber(value: unknown) {
  return typeof value === 'number' && Number.isFinite(value) ? value : null;
}

function formatCurrency(value: unknown, digits = 2) {
  const numericValue = safeNumber(value);
  return numericValue === null ? '—' : `₹${numericValue.toFixed(digits)}`;
}

function changePercent(stock: Stock) {
  const price = safeNumber(stock.price);
  const change = safeNumber(stock.change);
  if (price === null || change === null) return null;
  const previousPrice = price - change;
  if (!Number.isFinite(previousPrice) || previousPrice === 0) return null;
  return (change / previousPrice) * 100;
}

function buildMarkers(detail: StockDetail): ChartMarker[] {
  const markers: ChartMarker[] = [];
  const data = detail?.historical_data ?? [];
  if (!data.length) return markers;
  // RSI-based signals: oversold (<30) = BUY, overbought (>70) = SELL
  for (let i = 1; i < data.length; i++) {
    const prev = data[i - 1]; const cur = data[i];
    if (prev.rsi && cur.rsi) {
      if (prev.rsi < 30 && cur.rsi >= 30) {
        markers.push({ time: cur.date as Time, position: 'belowBar', color: '#10B981', shape: 'arrowUp', text: `BUY ₹${cur.close.toFixed(0)}` });
      } else if (prev.rsi > 70 && cur.rsi <= 70) {
        markers.push({ time: cur.date as Time, position: 'aboveBar', color: '#EF4444', shape: 'arrowDown', text: `SELL ₹${cur.close.toFixed(0)}` });
      }
    }
  }
  // Always mark the final prediction
  const last = data[data.length - 1];
  const isBull = detail.prediction.includes('Buy');
  markers.push({
    time: last.date as Time,
    position: isBull ? 'belowBar' : 'aboveBar',
    color: isBull ? '#10B981' : '#EF4444',
    shape: isBull ? 'arrowUp' : 'arrowDown',
    text: `${detail.prediction} ₹${last.close.toFixed(0)}`,
  });
  return markers;
}

export default function DashboardClient() {
  const [stocks, setStocks] = useState<Stock[]>([]);
  const [selected, setSelected] = useState<Stock | null>(null);
  const [detail, setDetail] = useState<StockDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [activeNav, setActiveNav] = useState('dashboard');
  const { lastMessage } = useStockWS();

  // Merge WS updates
  useEffect(() => {
    if (!lastMessage) return;
    const updated = uniqueNseStocks(JSON.parse(lastMessage.data) as Stock[]);
    setStocks(prev => {
      const map = new Map(prev.map(s => [s.symbol, s]));
      updated.forEach(s => map.set(s.symbol, s));
      return Array.from(map.values());
    });
    setSelected(prev => prev ?? pickDefaultStock(updated));
  }, [lastMessage]);

  // Initial fetch. Retry while the backend cache is still warming.
  useEffect(() => {
    let cancelled = false;
    let retryTimer: ReturnType<typeof setTimeout> | undefined;

    const fetchStocks = async () => {
      try {
        const res = await fetch(`${API}/api/top-stocks`, { cache: 'no-store' });
        if (!res.ok) throw new Error(`Failed to fetch stocks: ${res.status}`);
        const data = uniqueNseStocks(await res.json() as Stock[]);
        if (cancelled) return;

        setStocks(data);
        setSelected(prev => prev ?? pickDefaultStock(data));

        if (data.length === 0) {
          retryTimer = setTimeout(fetchStocks, 3000);
        }
      } catch (error) {
        console.error(error);
        if (!cancelled) retryTimer = setTimeout(fetchStocks, 3000);
      }
    };

    fetchStocks();

    return () => {
      cancelled = true;
      if (retryTimer) clearTimeout(retryTimer);
    };
  }, []);

  const visibleStocks = useMemo(() => {
    if (activeNav === 'signals') return stocks.filter(s => s.prediction !== 'Hold');
    if (activeNav === 'analytics') return [...stocks].sort((a, b) => Math.abs(changePercent(b) ?? 0) - Math.abs(changePercent(a) ?? 0));
    if (activeNav === 'portfolio') return stocks.filter(s => s.prediction.includes('Buy'));
    return stocks;
  }, [activeNav, stocks]);

  const activeViewLabel = useMemo(() => ({
    dashboard: 'Dashboard',
    markets: 'Markets',
    signals: 'Active Signals',
    analytics: 'Analytics',
    portfolio: 'Bullish Watchlist',
    settings: 'Settings',
    help: 'Help',
  }[activeNav] ?? 'Dashboard'), [activeNav]);

  useEffect(() => {
    if (visibleStocks.length === 0) return;
    setSelected(prev => {
      if (prev && visibleStocks.some(stock => stock.symbol === prev.symbol)) return prev;
      return pickDefaultStock(visibleStocks);
    });
  }, [visibleStocks]);

  // Fetch detail when selection changes
  const selectedSymbol = selected?.symbol;
  useEffect(() => {
    if (!selectedSymbol) return;
    setDetailLoading(true);
    fetch(`${API}/api/stock/${selectedSymbol}`)
      .then(r => r.json()).then((d: StockDetail) => setDetail(d))
      .catch(console.error)
      .finally(() => setDetailLoading(false));
  }, [selectedSymbol]);

  const ohlcData = (detail?.historical_data ?? []).map(d => ({
    time: d.date as Time, open: d.open, high: d.high, low: d.low, close: d.close,
  }));

  const line = (field: keyof HistoricalPoint) =>
    (detail?.historical_data ?? []).reduce<{ time: Time; value: number }[]>((acc, d) => {
      const v = d[field];
      if (typeof v === 'number' && !isNaN(v)) acc.push({ time: d.date as Time, value: v });
      return acc;
    }, []) ?? [];

  const markers = detail ? buildMarkers(detail) : [];
  const pct = selected ? changePercent(selected) : null;

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <div className="dashboard-shell" style={{ fontFamily: "'Inter', sans-serif" }}>
        {/* Left Sidebar */}
        <Sidebar active={activeNav} onChange={setActiveNav} />

        {/* Main area */}
        <div className="dashboard-main">
          <TopBar stocks={stocks} activeNav={activeNav} onNavChange={setActiveNav} onSelect={setSelected} />

          <div className="dashboard-content">
            {/* Center */}
            <div className="dashboard-center">
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 16, flexWrap: 'wrap' }}>
                <div>
                  <div style={{ fontSize: 11, color: '#475569', letterSpacing: '0.08em', textTransform: 'uppercase', fontWeight: 700 }}>
                    Current View
                  </div>
                  <h1 style={{ margin: 0, color: '#F1F5F9', fontSize: 22, lineHeight: 1.2 }}>{activeViewLabel}</h1>
                </div>
                <div style={{ color: '#64748B', fontSize: 12, fontFamily: 'JetBrains Mono,monospace' }}>
                  {visibleStocks.length} symbols
                </div>
              </div>

              {/* Chart Card */}
              <div style={{ background: '#0D1526', border: '1px solid rgba(59,130,246,0.12)', borderRadius: 14, overflow: 'hidden' }}>
                {/* Chart header */}
                <div style={{ padding: '14px 18px', borderBottom: '1px solid rgba(59,130,246,0.08)', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                  <span style={{ fontSize: 11, fontWeight: 700, color: '#94A3B8', letterSpacing: '0.08em', textTransform: 'uppercase' }}>AI Trade Signals</span>
                  <span style={{ fontSize: 11, color: '#475569', background: 'rgba(59,130,246,0.08)', border: '1px solid rgba(59,130,246,0.15)', borderRadius: 6, padding: '2px 10px' }}>OHLC · D1</span>
                </div>

                {/* Stock info bar */}
                {selected && (
                  <div style={{ padding: '10px 18px', borderBottom: '1px solid rgba(59,130,246,0.08)', display: 'flex', alignItems: 'center', gap: 16 }}>
                    <span style={{ fontWeight: 700, color: '#F1F5F9', fontSize: 15 }}>{selected.symbol.replace(/\.(NS|BO)$/, '')} — {selected.name}</span>
                    <span style={{ fontFamily: "'JetBrains Mono',monospace", fontWeight: 700, color: '#F1F5F9', fontSize: 15 }}>{formatCurrency(selected.price)}</span>
                    <span style={{ fontFamily: "'JetBrains Mono',monospace", fontWeight: 600, fontSize: 13, color: pct === null ? '#64748B' : pct >= 0 ? '#10B981' : '#EF4444' }}>
                      {pct === null ? '—' : `${pct >= 0 ? '+' : ''}${pct.toFixed(2)}%`}
                    </span>
                    <span style={{ marginLeft: 'auto', fontSize: 12, padding: '3px 10px', borderRadius: 6, fontWeight: 600,
                      background: selected.prediction.includes('Buy') ? 'rgba(16,185,129,0.15)' : selected.prediction === 'Hold' ? 'rgba(245,158,11,0.15)' : 'rgba(239,68,68,0.15)',
                      color: selected.prediction.includes('Buy') ? '#10B981' : selected.prediction === 'Hold' ? '#F59E0B' : '#EF4444',
                    }}>{selected.prediction}</span>
                  </div>
                )}

                {/* Chart */}
                <div style={{ padding: '0 0 4px', minHeight: 360 }}>
                  {detailLoading ? (
                    <div style={{ height: 360, display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#475569' }}>Loading chart…</div>
                  ) : ohlcData.length > 0 ? (
                    <TradingViewChart
                      data={ohlcData}
                      markers={markers}
                      sma20Data={line('sma20')}
                      sma50Data={line('sma50')}
                      sma200Data={line('sma200')}
                      rsiData={line('rsi')}
                      macdData={line('macd')}
                      macdSignalData={line('macd_signal')}
                      ema12Data={line('ema12')}
                      ema26Data={line('ema26')}
                      bbUpperData={line('bb_upper')}
                      bbMiddleData={line('bb_middle')}
                      bbLowerData={line('bb_lower')}
                      visibleIndicators={{ rsi: false, macd: false, sma: true, ema: false, bb: false, stoch: false, adx: false, cci: false, ichimoku: false }}
                      colors={{ backgroundColor: '#080C14', textColor: '#64748B' }}
                      height={380}
                    />
                  ) : (
                    <div style={{ height: 360, display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#475569' }}>
                      {stocks.length === 0 ? 'Fetching market data…' : 'Select a stock to view chart'}
                    </div>
                  )}
                </div>
              </div>

              {/* Signals Table */}
              <SignalsTable stocks={visibleStocks} selected={selected} onSelect={setSelected} />
            </div>

            {/* Right Panel */}
            <RightPanel stocks={stocks} apiUrl={API} selected={selected} onSelectStock={setSelected} />
          </div>
        </div>
      </div>
    </ThemeProvider>
  );
}
