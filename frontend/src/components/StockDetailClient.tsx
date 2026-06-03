'use client';

import { useState, useEffect, useRef } from 'react';
import { useRouter } from 'next/navigation';
import {
  Box, Typography, Paper, Chip, ThemeProvider, Tooltip, IconButton, Container,
} from '@mui/material';
import ArrowBackIcon from '@mui/icons-material/ArrowBack';
import TrendingUpIcon from '@mui/icons-material/TrendingUp';
import TrendingDownIcon from '@mui/icons-material/TrendingDown';
import RemoveIcon from '@mui/icons-material/Remove';
import CandlestickChartIcon from '@mui/icons-material/CandlestickChart';
import { TradingViewChart } from './TradingViewChart';
import theme from './theme';
import { ChartData, CandlestickData } from '../types/chart';
import { useStockWS } from '@/contexts/StockWSContext';

interface HistoricalDataPoint {
  date: string; open: number; high: number; low: number; close: number; volume: number;
  rsi?: number; macd?: number; macd_signal?: number; sma20?: number; sma50?: number;
  ema12?: number; ema26?: number; bb_upper?: number; bb_middle?: number; bb_lower?: number;
  stoch_k?: number; stoch_d?: number; sma200?: number; adx?: number; cci?: number;
  ichimoku_a?: number; ichimoku_b?: number; ichimoku_base_line?: number; ichimoku_conversion_line?: number;
}

export interface StockDetailData {
  symbol: string; name: string; price: number; change: number; prediction: string;
  predicted_price?: number; predicted_date?: string; historical_data: HistoricalDataPoint[];
}

interface StockDetailClientProps { stock: StockDetailData | null; }

type IndicatorKey = 'rsi' | 'macd' | 'sma' | 'ema' | 'bb' | 'stoch' | 'adx' | 'cci' | 'ichimoku';

const INDICATORS: { key: IndicatorKey; label: string; color: string }[] = [
  { key: 'rsi', label: 'RSI', color: '#FFC107' },
  { key: 'macd', label: 'MACD', color: '#2196F3' },
  { key: 'sma', label: 'SMA', color: '#E91E63' },
  { key: 'ema', label: 'EMA', color: '#4CAF50' },
  { key: 'bb', label: 'Bollinger', color: '#00BCD4' },
  { key: 'stoch', label: 'Stochastic', color: '#CDDC39' },
  { key: 'adx', label: 'ADX', color: '#795548' },
  { key: 'cci', label: 'CCI', color: '#9E9E9E' },
  { key: 'ichimoku', label: 'Ichimoku', color: '#607D8B' },
];

function getPredictionStyle(prediction: string) {
  const map: Record<string, { bg: string; color: string; border: string; Icon: React.ElementType }> = {
    "Strong Buy": { bg: "rgba(16,185,129,0.18)", color: "#34D399", border: "rgba(52,211,153,0.35)", Icon: TrendingUpIcon },
    "Buy": { bg: "rgba(16,185,129,0.12)", color: "#6EE7B7", border: "rgba(110,231,183,0.25)", Icon: TrendingUpIcon },
    "Hold": { bg: "rgba(245,158,11,0.15)", color: "#FCD34D", border: "rgba(252,211,77,0.25)", Icon: RemoveIcon },
    "Sell": { bg: "rgba(239,68,68,0.12)", color: "#FCA5A5", border: "rgba(252,165,165,0.25)", Icon: TrendingDownIcon },
    "Strong Sell": { bg: "rgba(239,68,68,0.2)", color: "#F87171", border: "rgba(248,113,113,0.35)", Icon: TrendingDownIcon },
  };
  return map[prediction] ?? { bg: "rgba(71,85,105,0.2)", color: "#94A3B8", border: "rgba(148,163,184,0.2)", Icon: RemoveIcon };
}

function StatCard({ label, value, subValue, accent }: { label: string; value: string; subValue?: string; accent?: string }) {
  return (
    <Box
      sx={{
        p: 2.5,
        borderRadius: '14px',
        background: 'rgba(13, 21, 38, 0.8)',
        border: '1px solid rgba(59, 130, 246, 0.12)',
        backdropFilter: 'blur(20px)',
        transition: 'border-color 250ms ease, box-shadow 250ms ease',
        '&:hover': {
          borderColor: 'rgba(59, 130, 246, 0.3)',
          boxShadow: '0 0 20px rgba(37, 99, 235, 0.1)',
        },
      }}
    >
      <Typography variant="caption" sx={{ color: '#475569', textTransform: 'uppercase', letterSpacing: '0.07em', fontSize: '0.68rem', display: 'block', mb: 1 }}>
        {label}
      </Typography>
      <Typography
        variant="h5"
        sx={{
          fontFamily: "'JetBrains Mono', monospace",
          fontWeight: 700,
          color: accent || '#F1F5F9',
          fontSize: { xs: '1.2rem', md: '1.5rem' },
          lineHeight: 1.2,
        }}
      >
        {value}
      </Typography>
      {subValue && (
        <Typography variant="caption" sx={{ color: '#475569', fontSize: '0.72rem', mt: 0.5, display: 'block' }}>
          {subValue}
        </Typography>
      )}
    </Box>
  );
}

export default function StockDetailClient({ stock: initialStock }: StockDetailClientProps) {
  const [stock, setStock] = useState<StockDetailData | null>(initialStock);
  const [visibleIndicators, setVisibleIndicators] = useState<Record<IndicatorKey, boolean>>({
    rsi: false, macd: false, sma: false, ema: false, bb: false,
    stoch: false, adx: false, cci: false, ichimoku: false,
  });
  const router = useRouter();
  // Stable ref — doesn't change on every price update, so WS effect runs once only
  const symbolRef = useRef(initialStock?.symbol);

  useEffect(() => { setStock(initialStock); symbolRef.current = initialStock?.symbol; }, [initialStock]);

  // ── Use shared WS context (no local socket) ───────────────────────────────
  const { lastMessage } = useStockWS();
  useEffect(() => {
    if (!lastMessage || !symbolRef.current) return;
    const updated: StockDetailData[] = JSON.parse(lastMessage.data);
    const found = updated.find(s => s.symbol === symbolRef.current);
    if (found) setStock(prev => prev ? { ...prev, price: found.price, change: found.change, prediction: found.prediction } : prev);
  }, [lastMessage]);

  if (!stock) {
    return (
      <ThemeProvider theme={theme}>
        <Container maxWidth="lg" sx={{ display: 'flex', justifyContent: 'center', alignItems: 'center', height: '100vh' }}>
          <Typography variant="h4" color="error">Stock not found</Typography>
        </Container>
      </ThemeProvider>
    );
  }

  const toggleIndicator = (key: IndicatorKey) =>
    setVisibleIndicators(prev => ({ ...prev, [key]: !prev[key] }));

  const pct = stock.price > 0 ? ((stock.change / (stock.price - stock.change)) * 100) : 0;
  const isUp = stock.change >= 0;
  const predStyle = getPredictionStyle(stock.prediction);
  const PredIcon = predStyle.Icon;

  const makeChartData = (field: keyof HistoricalDataPoint) =>
    stock.historical_data.reduce<ChartData[]>((acc, d) => {
      const val = d[field];
      if (typeof val === 'number' && !isNaN(val)) acc.push({ time: d.date, value: val });
      return acc;
    }, []);

  const ohlcData: CandlestickData[] = stock.historical_data.map(d => ({
    time: d.date, open: d.open, high: d.high, low: d.low, close: d.close,
  }));

  return (
    <ThemeProvider theme={theme}>
      {/* Ambient bg */}
      <Box className="ambient-bg">
        <Box className="ambient-blob ambient-blob-1" />
        <Box className="ambient-blob ambient-blob-2" />
      </Box>

      {/* Header */}
      <Box
        component="header"
        sx={{
          position: 'sticky', top: 0, zIndex: 100,
          backdropFilter: 'blur(24px)', WebkitBackdropFilter: 'blur(24px)',
          background: 'rgba(8, 12, 20, 0.88)',
          borderBottom: '1px solid rgba(59, 130, 246, 0.1)',
        }}
      >
        <Box sx={{ maxWidth: 1440, mx: 'auto', px: { xs: 2, md: 4 }, py: 1.5, display: 'flex', alignItems: 'center', gap: 2 }}>
          <Tooltip title="Back to Market">
            <IconButton
              onClick={() => router.back()}
              sx={{
                color: '#64748B', borderRadius: '10px', border: '1px solid rgba(59,130,246,0.15)',
                '&:hover': { color: '#3B82F6', background: 'rgba(59,130,246,0.08)', borderColor: 'rgba(59,130,246,0.35)' },
              }}
            >
              <ArrowBackIcon sx={{ fontSize: 20 }} />
            </IconButton>
          </Tooltip>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5 }}>
            <Box
              sx={{
                width: 36, height: 36, borderRadius: '10px',
                background: 'linear-gradient(135deg, rgba(37,99,235,0.25) 0%, rgba(14,165,233,0.15) 100%)',
                border: '1px solid rgba(59,130,246,0.3)',
                display: 'flex', alignItems: 'center', justifyContent: 'center',
              }}
            >
              <CandlestickChartIcon sx={{ color: '#3B82F6', fontSize: 18 }} />
            </Box>
            <Box>
              <Typography variant="h6" sx={{ fontWeight: 700, color: '#F1F5F9', fontSize: '0.95rem', lineHeight: 1.1 }}>
                {stock.symbol.replace('.NS', '').replace('.BO', '')}
              </Typography>
              <Typography variant="caption" sx={{ color: '#475569', fontSize: '0.65rem' }}>
                {stock.symbol.endsWith('.NS') ? 'NSE' : 'BSE'}
              </Typography>
            </Box>
          </Box>
          <Box sx={{ flex: 1 }} />
          <Chip
            icon={<PredIcon sx={{ fontSize: 14 }} />}
            label={stock.prediction}
            size="small"
            sx={{
              background: predStyle.bg, color: predStyle.color,
              border: `1px solid ${predStyle.border}`,
              fontWeight: 600, fontSize: '0.78rem', borderRadius: '8px',
              '& .MuiChip-icon': { color: predStyle.color },
            }}
          />
        </Box>
      </Box>

      {/* Main */}
      <Box
        component="main"
        sx={{
          maxWidth: 1440, mx: 'auto', px: { xs: 2, md: 4 }, py: { xs: 3, md: 5 },
          position: 'relative', zIndex: 1,
        }}
      >
        {/* Company name */}
        <Box sx={{ mb: 4 }}>
          <Typography
            variant="h4"
            component="h1"
            sx={{
              fontWeight: 800, letterSpacing: '-0.025em', color: '#F1F5F9',
              fontSize: { xs: '1.5rem', md: '2rem' }, lineHeight: 1.2, mb: 0.5,
            }}
          >
            {stock.name}
          </Typography>
          <Typography variant="body2" sx={{ color: '#475569' }}>
            {stock.symbol}
          </Typography>
        </Box>

        {/* Stats grid */}
        <Box sx={{ display: 'grid', gridTemplateColumns: { xs: '1fr 1fr', md: 'repeat(4, 1fr)' }, gap: 2, mb: 4 }}>
          <StatCard
            label="Current Price"
            value={`₹${stock.price.toFixed(2)}`}
            accent="#F1F5F9"
          />
          <StatCard
            label="Daily Change"
            value={`${isUp ? '+' : ''}${pct.toFixed(2)}%`}
            subValue={`₹${Math.abs(stock.change).toFixed(2)} abs.`}
            accent={isUp ? '#10B981' : '#EF4444'}
          />
          <StatCard
            label="AI Signal"
            value={stock.prediction}
            accent={predStyle.color}
          />
          <StatCard
            label="Target Price"
            value={stock.predicted_price ? `₹${stock.predicted_price.toFixed(2)}` : 'Calculating…'}
            subValue={stock.predicted_date ? `by ${stock.predicted_date}` : undefined}
            accent={
              stock.predicted_price
                ? stock.predicted_price > stock.price ? '#10B981' : '#EF4444'
                : '#64748B'
            }
          />
        </Box>

        {/* Chart section */}
        <Paper
          sx={{
            p: { xs: 2, md: 3 },
            background: 'rgba(13, 21, 38, 0.85)',
            backdropFilter: 'blur(20px)',
            border: '1px solid rgba(59, 130, 246, 0.12)',
            borderRadius: '18px',
          }}
        >
          {/* Indicator toggles */}
          <Box sx={{ mb: 3 }}>
            <Typography variant="caption" sx={{ color: '#475569', textTransform: 'uppercase', letterSpacing: '0.07em', fontSize: '0.68rem', display: 'block', mb: 1.5 }}>
              Technical Indicators
            </Typography>
            <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 1 }}>
              {INDICATORS.map(({ key, label, color }) => {
                const active = visibleIndicators[key];
                return (
                  <Box
                    key={key}
                    component="button"
                    onClick={() => toggleIndicator(key)}
                    aria-pressed={active}
                    aria-label={`Toggle ${label} indicator`}
                    sx={{
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: 0.75,
                      px: 1.5,
                      py: 0.6,
                      borderRadius: '20px',
                      fontSize: '0.78rem',
                      fontWeight: 500,
                      fontFamily: "'Inter', sans-serif",
                      cursor: 'pointer',
                      transition: 'all 150ms ease',
                      border: `1px solid ${active ? color + '55' : 'rgba(59,130,246,0.15)'}`,
                      background: active ? `${color}22` : 'transparent',
                      color: active ? color : '#64748B',
                      '&:hover': {
                        borderColor: color + '66',
                        color: color,
                        background: `${color}11`,
                      },
                      '&:focus-visible': {
                        outline: `2px solid ${color}`,
                        outlineOffset: 2,
                      },
                    }}
                  >
                    <Box
                      aria-hidden="true"
                      sx={{
                        width: 8, height: 8, borderRadius: '50%',
                        background: active ? color : 'rgba(148,163,184,0.4)',
                        transition: 'background 150ms ease',
                        flexShrink: 0,
                      }}
                    />
                    {label}
                  </Box>
                );
              })}
            </Box>
          </Box>

          {/* Chart */}
          <Box
            sx={{
              borderRadius: '12px',
              overflow: 'hidden',
              border: '1px solid rgba(59, 130, 246, 0.08)',
            }}
          >
            <TradingViewChart
              data={ohlcData}
              rsiData={makeChartData('rsi')}
              macdData={makeChartData('macd')}
              macdSignalData={makeChartData('macd_signal')}
              sma20Data={makeChartData('sma20')}
              sma50Data={makeChartData('sma50')}
              sma200Data={makeChartData('sma200')}
              ema12Data={makeChartData('ema12')}
              ema26Data={makeChartData('ema26')}
              bbUpperData={makeChartData('bb_upper')}
              bbMiddleData={makeChartData('bb_middle')}
              bbLowerData={makeChartData('bb_lower')}
              stochKData={makeChartData('stoch_k')}
              stochDData={makeChartData('stoch_d')}
              adxData={makeChartData('adx')}
              cciData={makeChartData('cci')}
              ichimokuAData={makeChartData('ichimoku_a')}
              ichimokuBData={makeChartData('ichimoku_b')}
              ichimokuBaseLineData={makeChartData('ichimoku_base_line')}
              ichimokuConversionLineData={makeChartData('ichimoku_conversion_line')}
              visibleIndicators={visibleIndicators}
              colors={{
                backgroundColor: '#0D1526',
                textColor: '#64748B',
              }}
            />
          </Box>

          {/* Chart legend */}
          <Box sx={{ mt: 2, display: 'flex', flexWrap: 'wrap', gap: 1.5 }}>
            {INDICATORS.filter(i => visibleIndicators[i.key]).map(({ label, color }) => (
              <Box key={label} sx={{ display: 'flex', alignItems: 'center', gap: 0.5 }}>
                <Box sx={{ width: 16, height: 2, borderRadius: 1, background: color }} />
                <Typography variant="caption" sx={{ color: '#64748B', fontSize: '0.7rem' }}>{label}</Typography>
              </Box>
            ))}
          </Box>
        </Paper>

        {/* Disclaimer */}
        <Box sx={{ mt: 4, textAlign: 'center' }}>
          <Typography variant="caption" sx={{ color: '#334155', fontSize: '0.72rem' }}>
            ⚠ AI predictions are for informational purposes only and do not constitute financial advice. Past performance is not indicative of future results.
          </Typography>
        </Box>
      </Box>
    </ThemeProvider>
  );
}
