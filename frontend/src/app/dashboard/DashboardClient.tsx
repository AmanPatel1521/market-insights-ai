'use client';
import { useMemo, useState, useEffect } from 'react';
import { useStockWS } from '@/contexts/StockWSContext';
import { TradingViewChart, ChartMarker } from '@/components/TradingViewChart';
import { ThemeProvider, CssBaseline, Dialog, DialogTitle, DialogContent, FormControlLabel, Switch, IconButton, Button } from '@mui/material';
import CloseIcon from '@mui/icons-material/Close';
import KeyIcon from '@mui/icons-material/Key';
import { providerNotice } from '@/lib/chartForecast';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import theme from '@/components/theme';
import Sidebar from './components/Sidebar';
import TopBar from './components/TopBar';
import SignalsTable from './components/SignalsTable';
import RightPanel from './components/RightPanel';
import { Time } from 'lightweight-charts';
import { displaySymbol, formatMarketPrice, latestStock, MarketStock as Stock, priceSource, uniqueDashboardSymbols } from '@/lib/marketSymbols';

export type { Stock };
export interface HistoricalPoint {
  date: string; open: number; high: number; low: number; close: number;
  volume: number; rsi?: number; macd?: number; macd_signal?: number;
  sma20?: number; sma50?: number; sma200?: number; ema12?: number; ema26?: number;
  bb_upper?: number; bb_lower?: number; bb_middle?: number;
}
export interface StockDetail extends Stock { historical_data: HistoricalPoint[]; }

const API = process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000';
const CHART_INDICATORS = { rsi: false, macd: false, sma: true, ema: false, bb: false, stoch: false, adx: false, cci: false, ichimoku: false };

function GeminiAccessCheck() {
  const [status, setStatus] = useState('');
  const checking = status === 'checking';
  const checkAccess = async () => {
    setStatus('checking');
    try {
      const response = await fetch(`${API}/api/gemini/check`, { method: 'POST', signal: AbortSignal.timeout(22000) });
      if (!response.ok) throw new Error();
      const result = await response.json();
      setStatus(result.status || 'unavailable');
    } catch {
      setStatus('offline');
    }
  };
  const message = status === 'ok' ? 'Google accepted the text-only key check.'
    : status === 'not_configured' ? 'No Gemini key configured. Local analysis only.'
    : status === 'offline' ? 'Could not reach the local key check.'
    : status && !checking ? providerNotice(status) : null;
  return (
    <div style={{ borderTop: '1px solid #263448', marginTop: 12, paddingTop: 16 }}>
      <Button variant="outlined" color="secondary" onClick={checkAccess} disabled={checking}
        startIcon={<KeyIcon />} sx={{ letterSpacing: 0, minWidth: 194 }}>
        {checking ? 'Checking access...' : 'Check Gemini access'}
      </Button>
      <div role="status" style={{ marginTop: 8, fontSize: 14, color: status === 'ok' ? '#34D399' : '#FBBF24' }}>
        {message}
      </div>
      {['access_denied', 'blocked_key', 'not_configured'].includes(status) && (
        <a href="https://aistudio.google.com/apikey" target="_blank" rel="noopener noreferrer"
          style={{ color: '#7DD3FC', fontSize: 14 }}>Manage Google AI Studio keys</a>
      )}
    </div>
  );
}

function pickDefaultStock(stocks: Stock[]) {
  return stocks.find(s => s.prediction === 'Strong Buy') || stocks[0] || null;
}

function safeNumber(value: unknown) {
  return typeof value === 'number' && Number.isFinite(value) ? value : null;
}

function changePercent(stock: Stock) {
  const price = safeNumber(stock.price);
  const change = safeNumber(stock.change);
  if (price === null || change === null) return null;
  const previousPrice = price - change;
  if (!Number.isFinite(previousPrice) || previousPrice === 0) return null;
  return (change / previousPrice) * 100;
}

function buildMarkers(detail: StockDetail, prediction: string): ChartMarker[] {
  const markers: ChartMarker[] = [];
  const data = detail?.historical_data ?? [];
  if (!data.length) return markers;
  // RSI-based signals: oversold (<30) = BUY, overbought (>70) = SELL
  for (let i = 1; i < data.length; i++) {
    const prev = data[i - 1]; const cur = data[i];
    if (prev.rsi && cur.rsi) {
      if (prev.rsi < 30 && cur.rsi >= 30) {
        markers.push({ time: cur.date as Time, position: 'belowBar', color: '#10B981', shape: 'arrowUp' });
      } else if (prev.rsi > 70 && cur.rsi <= 70) {
        markers.push({ time: cur.date as Time, position: 'aboveBar', color: '#EF4444', shape: 'arrowDown' });
      }
    }
  }
  // Always mark the final prediction
  const last = data[data.length - 1];
  const isBull = prediction.includes('Buy');
  const isHold = prediction === 'Hold';
  markers.push({
    time: last.date as Time,
    position: isBull ? 'belowBar' : 'aboveBar',
    color: isHold ? '#FBBF24' : isBull ? '#10B981' : '#EF4444',
    shape: isHold ? 'circle' : isBull ? 'arrowUp' : 'arrowDown',
  });
  return markers;
}

export default function DashboardClient() {
  const [snapshot, setSnapshot] = useState<Stock[]>([]);
  const [selection, setSelection] = useState<string>();
  const [detail, setDetail] = useState<StockDetail | null>(null);
  const [failedSymbol, setFailedSymbol] = useState<string>();
  const [activeNav, setActiveNav] = useState('dashboard');
  const router = useRouter();
  const [panel, setPanel] = useState('');
  const [sma, setSma] = useState(true);
  const [showMarkers, setShowMarkers] = useState(true);
  const [experimental, setExperimental] = useState(false);
  const indicators = useMemo(() => ({ ...CHART_INDICATORS, sma }), [sma]);
  useEffect(() => {
    setSma(localStorage.getItem('chart.sma') !== 'false');
    setShowMarkers(localStorage.getItem('chart.markers') !== 'false');
    setExperimental(localStorage.getItem('dashboard.experimentalSignals') === 'true');
  }, []);
  const navigate = (id: string) => {
    if (id === 'markets') return router.push('/markets');
    if (id === 'settings' || id === 'help') return setPanel(id);
    setActiveNav(id);
    document.querySelector('.dashboard-center')?.scrollIntoView({ block: 'start' });
    document.querySelector('.dashboard-center')?.scrollTo(0, 0);
  };
  const { quotes } = useStockWS();
  const stocks = useMemo(() => {
    const rows = new Map(snapshot.map(stock => [stock.symbol, stock]));
    for (const stock of quotes.values()) rows.set(stock.symbol, latestStock(rows.get(stock.symbol), stock));
    return Array.from(rows.values(), stock =>
      experimental && stock.prediction === 'Hold' && stock.experimental_signal
        ? { ...stock, prediction: stock.experimental_signal }
        : stock
    );
  }, [snapshot, quotes, experimental]);

  // Initial fetch. Retry while the backend cache is still warming.
  useEffect(() => {
    let cancelled = false;
    let retryTimer: ReturnType<typeof setTimeout> | undefined;

    const fetchStocks = async () => {
      try {
        const res = await fetch(`${API}/api/top-stocks`, { cache: 'no-store' });
        if (!res.ok) throw new Error(`Failed to fetch stocks: ${res.status}`);
        const data = uniqueDashboardSymbols(await res.json() as Stock[]);
        if (cancelled) return;

        setSnapshot(data);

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

  const selected = visibleStocks.find(stock => stock.symbol === selection) ?? pickDefaultStock(visibleStocks);
  const selectedSymbol = selected?.symbol;
  const snapshotTime = selected?.snapshot_time;
  const setSelected = (stock: Stock) => {
    if (!visibleStocks.some(row => row.symbol === stock.symbol)) setActiveNav('dashboard');
    setSelection(stock.symbol);
    document.querySelector('.dashboard-center')?.scrollTo(0, 0);
    document.querySelector('.dashboard-content')?.scrollTo(0, 0);
  };
  useEffect(() => { setSelection(selectedSymbol); }, [selectedSymbol]);

  // Reload indicators on model refresh. Only the current candle changes on ticks.
  useEffect(() => {
    if (!selectedSymbol) return;
    const controller = new AbortController();
    setFailedSymbol(undefined);
    fetch(`${API}/api/stock/${encodeURIComponent(selectedSymbol)}`, { signal: controller.signal })
      .then(r => {
        if (!r.ok) throw new Error('History unavailable');
        return r.json();
      })
      .then((d: StockDetail) => { if (!controller.signal.aborted) setDetail(d); })
      .catch(() => { if (!controller.signal.aborted) setFailedSymbol(selectedSymbol); });
    return () => controller.abort();
  }, [selectedSymbol, snapshotTime]);

  const history = detail?.symbol === selectedSymbol ? detail?.historical_data : undefined;
  const ohlcData = useMemo(() => (history ?? []).map(d => ({
    time: d.date as Time, open: d.open, high: d.high, low: d.low, close: d.close,
  })), [history]);

  const line = (field: keyof HistoricalPoint) =>
    (history ?? []).reduce<{ time: Time; value: number }[]>((acc, d) => {
      const v = d[field];
      if (typeof v === 'number' && !isNaN(v)) acc.push({ time: d.date as Time, value: v });
      return acc;
    }, []) ?? [];

  const prediction = selected?.prediction;
  const markers = useMemo(() => detail && prediction ? buildMarkers(detail, prediction) : [], [detail, prediction]);
  const pct = selected ? changePercent(selected) : null;

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <div className="dashboard-shell" style={{ fontFamily: "'Inter', sans-serif" }}>
        {/* Left Sidebar */}
        <Sidebar active={activeNav} onChange={navigate} />
        <Dialog open={!!panel} onClose={() => setPanel('')} fullWidth maxWidth="xs" aria-labelledby="panel-title">
          <DialogTitle id="panel-title">
            {panel === 'settings' ? 'Dashboard settings' : 'Market data and signals'}
            <IconButton aria-label="Close" onClick={() => setPanel('')} sx={{float:'right'}}><CloseIcon /></IconButton>
          </DialogTitle>
          <DialogContent>
            {panel === 'settings' ? (
              <div style={{display:'grid'}}>
                <FormControlLabel label="Moving averages" control={<Switch checked={sma} onChange={(_, value) => {
                  localStorage.setItem('chart.sma', String(value)); setSma(value);
                }} />} />
                <FormControlLabel label="Signal markers" control={<Switch checked={showMarkers} onChange={(_, value) => {
                  localStorage.setItem('chart.markers', String(value)); setShowMarkers(value);
                }} />} />
                <FormControlLabel label="Experimental NSE signals" control={<Switch checked={experimental} onChange={(_, value) => {
                  localStorage.setItem('dashboard.experimentalSignals', String(value)); setExperimental(value);
                }} />} />
                <GeminiAccessCheck />
              </div>
            ) : (
              <dl style={{lineHeight:1.6}}>
                <dt>Quote time</dt><dd>Yahoo Finance time in IST. Snapshots use the latest daily bar. Prices may be delayed.</dd>
                <dt>Forecast</dt><dd>Five daily bars ahead, recalculated every five minutes. Targets are estimates and may be wrong.</dd>
                <dt>Portfolio</dt><dd>A watchlist of Buy and Strong Buy signals. No brokerage account is connected.</dd>
                <dt>Gold</dt><dd>XAUUSD uses the GC=F gold futures contract. Spot prices may differ.</dd>
              </dl>
            )}
          </DialogContent>
        </Dialog>

        {/* Main area */}
        <div className="dashboard-main">
          <TopBar stocks={stocks} activeNav={activeNav} onNavChange={navigate} onSelect={setSelected} />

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
                  <div style={{ padding: '10px 18px', borderBottom: '1px solid rgba(59,130,246,0.08)', display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
                    <Link href={`/stock/${encodeURIComponent(selected.symbol)}`} prefetch={false} style={{ fontWeight: 700, color: '#F1F5F9', fontSize: 15, textDecoration: 'underline', textUnderlineOffset: 3 }}>{displaySymbol(selected.symbol)} — {selected.name}</Link>
                    <span style={{ fontFamily: "'JetBrains Mono',monospace", fontWeight: 700, color: '#F1F5F9', fontSize: 15 }}>{formatMarketPrice(selected.symbol, selected.price)}</span>
                    <span style={{ fontFamily: "'JetBrains Mono',monospace", fontWeight: 600, fontSize: 13, color: pct === null ? '#64748B' : pct >= 0 ? '#10B981' : '#EF4444' }}>
                      {pct === null ? '—' : `${pct >= 0 ? '+' : ''}${pct.toFixed(2)}%`}
                    </span>
                    <span style={{ fontSize: 12, color: '#94A3B8' }}>{priceSource(selected)}</span>
                    {selected.predicted_price != null && <span style={{ fontSize: 12, color: '#CBD5E1' }}>
                      Target {formatMarketPrice(selected.symbol, selected.predicted_price)} {selected.predicted_date && `by ${selected.predicted_date}`}
                    </span>}
                    <span style={{ marginLeft: 'auto', fontSize: 12, padding: '3px 10px', borderRadius: 6, fontWeight: 600,
                      background: selected.prediction.includes('Buy') ? 'rgba(16,185,129,0.15)' : selected.prediction === 'Hold' ? 'rgba(245,158,11,0.15)' : 'rgba(239,68,68,0.15)',
                      color: selected.prediction.includes('Buy') ? '#10B981' : selected.prediction === 'Hold' ? '#F59E0B' : '#EF4444',
                    }}>{selected.prediction}{selected.experimental_signal === selected.prediction && ' · Experimental'}</span>
                  </div>
                )}

                {/* Chart */}
                <div style={{ padding: '0 0 4px', minHeight: 360 }}>
                  {selected && !history && failedSymbol !== selectedSymbol ? (
                    <div style={{ height: 360, display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#475569' }}>Loading chart…</div>
                  ) : ohlcData.length > 0 ? (
                    <TradingViewChart
                      data={ohlcData}
                      quote={selected}
                      markers={showMarkers ? markers : undefined}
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
                      visibleIndicators={indicators}
                      colors={{ backgroundColor: '#080C14', textColor: '#64748B' }}
                      height={380}
                    />
                  ) : (
                    <div style={{ height: 360, display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#475569' }}>
                      {stocks.length === 0 ? 'Fetching market data…' : failedSymbol && failedSymbol === selectedSymbol ? 'Chart history unavailable' : 'Select a stock to view chart'}
                    </div>
                  )}
                </div>
              </div>

              {/* Signals Table */}
              <SignalsTable key={activeNav} view={activeNav} loading={!stocks.length} stocks={visibleStocks} selected={selected} onSelect={setSelected} />
            </div>

            {/* Right Panel */}
            <RightPanel stocks={stocks} apiUrl={API} selected={selected} onSelectStock={setSelected} />
          </div>
        </div>
      </div>
    </ThemeProvider>
  );
}
