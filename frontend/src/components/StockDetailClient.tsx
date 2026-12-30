'use client';

import { useEffect } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import {
  Box, Typography, Chip, ThemeProvider, Tooltip, IconButton, Container,
} from '@mui/material';
import ArrowBackIcon from '@mui/icons-material/ArrowBack';
import TrendingUpIcon from '@mui/icons-material/TrendingUp';
import TrendingDownIcon from '@mui/icons-material/TrendingDown';
import RemoveIcon from '@mui/icons-material/Remove';
import CandlestickChartIcon from '@mui/icons-material/CandlestickChart';
import { TradingViewChart } from './TradingViewChart';
import { useChartBars } from './useChartBars';
import theme from './theme';
import type { HistoricalPoint } from '@/types/chart';
import { useStockWS } from '@/contexts/StockWSContext';
import { displaySymbol, formatMarketPrice, latestStock, marketLabel, MarketStock, priceSource } from '@/lib/marketSymbols';

export interface StockDetailData extends MarketStock {
  historical_data: HistoricalPoint[];
}
interface StockDetailClientProps { stock: StockDetailData | null; }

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
  const router = useRouter();
  const backPath = useSearchParams().get('from') === 'markets' ? '/markets' : '/dashboard';
  const { quotes } = useStockWS();
  const stock = initialStock ? latestStock(quotes.get(initialStock.symbol), initialStock) : null;
  const snapshotTime = stock?.snapshot_time;
  useEffect(() => {
    if (snapshotTime && snapshotTime > (initialStock?.snapshot_time ?? 0)) router.refresh();
  }, [snapshotTime, initialStock?.snapshot_time, router]);

  const history = initialStock?.historical_data;
  const chartData = useChartBars(stock, history);
  const { interval, signal, target, horizon, change } = chartData;
  if (!stock || !history) {
    return (
      <ThemeProvider theme={theme}>
        <Container maxWidth="lg" sx={{ display: 'flex', justifyContent: 'center', alignItems: 'center', height: '100vh' }}>
          <Box sx={{textAlign:'center'}}>
            <Typography variant="h5" color="error">Stock data unavailable</Typography>
            <a href={backPath}>Back to Market</a>
          </Box>
        </Container>
      </ThemeProvider>
    );
  }

  const pct = stock.price > 0 ? ((stock.change / (stock.price - stock.change)) * 100) : 0;
  const isUp = stock.change >= 0;
  const predStyle = getPredictionStyle(signal);
  const PredIcon = predStyle.Icon;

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
              aria-label="Back to Market"
              onClick={() => router.push(backPath)}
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
                {displaySymbol(stock.symbol)}
              </Typography>
              <Typography variant="caption" sx={{ color: '#475569', fontSize: '0.65rem' }}>
                {marketLabel(stock.symbol)}
              </Typography>
            </Box>
          </Box>
          <Box sx={{ flex: 1 }} />
          <Chip
            icon={<PredIcon sx={{ fontSize: 14 }} />}
            label={signal}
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
          position: 'relative',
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
            value={formatMarketPrice(stock.symbol, stock.price)}
            subValue={priceSource(stock)}
            accent="#F1F5F9"
          />
          <StatCard
            label="Daily Change"
            value={`${isUp ? '+' : ''}${pct.toFixed(2)}%`}
            subValue={`${formatMarketPrice(stock.symbol, Math.abs(stock.change))} abs.`}
            accent={isUp ? '#10B981' : '#EF4444'}
          />
          <StatCard
            label={`AI Signal · ${horizon}`}
            value={signal}
            accent={predStyle.color}
          />
          <StatCard
            label={`Target Price · ${horizon}`}
            value={target ? formatMarketPrice(stock.symbol, target) : '—'}
            subValue={interval === '1d' && stock.predicted_date ? `by ${stock.predicted_date}`
              : change != null ? `${change > 0 ? '+' : ''}${change.toFixed(2)}%` : undefined}
            accent={
              target
                ? target > stock.price ? '#10B981' : '#EF4444'
                : '#64748B'
            }
          />
        </Box>

        <TradingViewChart chartData={chartData} quote={stock} height={540} />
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
