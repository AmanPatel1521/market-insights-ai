'use client';

import { useEffect, useState, useCallback, useRef, memo, useMemo } from 'react';
import { useRouter } from 'next/navigation';
import {
  ThemeProvider,
  CssBaseline,
  Box,
  TextField,
  InputAdornment,
  Typography,
  Button,
  IconButton,
  Tooltip,
  Chip,
  Alert,
} from '@mui/material';
import SearchIcon from '@mui/icons-material/Search';
import AutoGraphIcon from '@mui/icons-material/AutoGraph';
import ImageSearchIcon from '@mui/icons-material/ImageSearch';
import TrendingUpIcon from '@mui/icons-material/TrendingUp';
import TrendingDownIcon from '@mui/icons-material/TrendingDown';
import RefreshIcon from '@mui/icons-material/Refresh';
import FilterListIcon from '@mui/icons-material/FilterList';
import theme from '@/components/theme';
import StockTable from '@/components/StockTable';
import { useStockWS } from '@/contexts/StockWSContext';

// ── Validate env var once at module scope ──────────────────────
const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000';

interface Stock {
  symbol: string;
  name: string;
  price: number;
  change: number;
  prediction: string;
  predicted_price?: number;
}

const PRICE_FILTERS = [
  { label: 'All', value: 'All' },
  { label: '₹0–100', value: '0-100' },
  { label: '₹101–200', value: '101-200' },
  { label: '₹201–300', value: '201-300' },
  { label: '₹301–500', value: '301-500' },
  { label: '₹500+', value: '500-999999' },
];

const PREDICTION_FILTERS = [
  { label: 'All Signals', value: 'All', color: undefined as 'default' | 'success' | 'warning' | 'error' | undefined },
  { label: 'Strong Buy', value: 'Strong Buy', color: 'success' as const },
  { label: 'Buy', value: 'Buy', color: 'success' as const },
  { label: 'Hold', value: 'Hold', color: 'warning' as const },
  { label: 'Sell', value: 'Sell', color: 'error' as const },
  { label: 'Strong Sell', value: 'Strong Sell', color: 'error' as const },
];

// Memoised so it doesn't re-render on every parent tick
const MarketSummaryBar = memo(function MarketSummaryBar({ stocks }: { stocks: Stock[] }) {
  // useMemo prevents 4 filter passes on every WebSocket update
  const stats = useMemo(() => [
    {
      label: 'Bullish Signals',
      value: stocks.filter(s => s.prediction === 'Strong Buy' || s.prediction === 'Buy').length,
      icon: <TrendingUpIcon sx={{ fontSize: 16 }} />,
      color: '#10B981',
    },
    {
      label: 'Bearish Signals',
      value: stocks.filter(s => s.prediction === 'Sell' || s.prediction === 'Strong Sell').length,
      icon: <TrendingDownIcon sx={{ fontSize: 16 }} />,
      color: '#EF4444',
    },
    {
      label: 'Gainers',
      value: stocks.filter(s => s.change > 0).length,
      icon: <TrendingUpIcon sx={{ fontSize: 16 }} />,
      color: '#34D399',
    },
    {
      label: 'Losers',
      value: stocks.filter(s => s.change < 0).length,
      icon: <TrendingDownIcon sx={{ fontSize: 16 }} />,
      color: '#F87171',
    },
    { label: 'Tracked Stocks', value: stocks.length, icon: null, color: '#94A3B8' },
  ], [stocks]);

  return (
    <Box
      sx={{
        display: 'flex',
        gap: { xs: 1.5, md: 3 },
        flexWrap: 'wrap',
        mb: 4,
        p: { xs: 2, md: 3 },
        borderRadius: '14px',
        background: 'rgba(13, 21, 38, 0.8)',
        border: '1px solid rgba(59, 130, 246, 0.12)',
        backdropFilter: 'blur(20px)',
      }}
    >
      {stats.map((stat) => (
        <Box key={stat.label} sx={{ display: 'flex', alignItems: 'center', gap: 1.5, flex: { xs: '1 1 40%', md: '0 0 auto' } }}>
          {stat.icon && (
            <Box sx={{ color: stat.color, display: 'flex', alignItems: 'center' }}>{stat.icon}</Box>
          )}
          <Box>
            <Typography variant="h6" sx={{ fontFamily: "'JetBrains Mono', monospace", color: stat.color, fontWeight: 600, lineHeight: 1.2, fontSize: { xs: '1.1rem', md: '1.3rem' } }}>
              {stat.value}
            </Typography>
            <Typography variant="caption" sx={{ color: '#475569', fontSize: '0.7rem', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
              {stat.label}
            </Typography>
          </Box>
        </Box>
      ))}
    </Box>
  );
});

export default function HomePage() {
  const [stocks, setStocks] = useState<Stock[]>([]);
  const [loading, setLoading] = useState(true);
  const [fetchError, setFetchError] = useState<string | null>(null);
  const [priceRange, setPriceRange] = useState('All');
  const [searchQuery, setSearchQuery] = useState('');
  const [debouncedQuery, setDebouncedQuery] = useState('');
  const [predictionFilter, setPredictionFilter] = useState('All');
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);
  const router = useRouter();
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  // ── Shared WebSocket from context (no local WS here anymore) ──
  const { connected: wsConnected, lastMessage } = useStockWS();

  // Apply live updates from shared WS
  useEffect(() => {
    if (!lastMessage) return;
    const updatedStocks: Stock[] = JSON.parse(lastMessage.data);
    setStocks((prev) => {
      const map = new Map(prev.map(s => [s.symbol, s]));
      updatedStocks.forEach(s => map.set(s.symbol, s));
      return Array.from(map.values());
    });
    setLastUpdated(new Date());
  }, [lastMessage]);

  // ── Debounce search ────────────────────────────────────────────
  useEffect(() => {
    if (debounceRef.current) clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(() => setDebouncedQuery(searchQuery), 350);
    return () => { if (debounceRef.current) clearTimeout(debounceRef.current); };
  }, [searchQuery]);

  // ── Data fetching with env guard ───────────────────────────────
  const fetchStocks = useCallback(async () => {
    setLoading(true);
    setFetchError(null);

    let url = `${API_URL}/api/top-stocks`;
    if (debouncedQuery) {
      url = `${API_URL}/api/search-stocks?query=${encodeURIComponent(debouncedQuery)}`;
    } else if (priceRange !== 'All') {
      const [min, max] = priceRange.split('-');
      url = `${API_URL}/api/top-stocks?min_price=${min}&max_price=${max}`;
    }

    try {
      const res = await fetch(url, { cache: 'no-store' });
      if (!res.ok) throw new Error(`Server error: ${res.status}`);
      const data = await res.json();
      setStocks(data);
      setLastUpdated(new Date());
    } catch (error) {
      const msg = error instanceof Error ? error.message : 'Failed to load stocks';
      setFetchError(msg);
      console.error('[fetchStocks]', error);
    } finally {
      setLoading(false);
    }
  }, [debouncedQuery, priceRange]);

  useEffect(() => {
    fetchStocks();
  }, [fetchStocks]);

  const filteredByPrediction = useMemo(
    () => predictionFilter === 'All' ? stocks : stocks.filter(s => s.prediction === predictionFilter),
    [stocks, predictionFilter],
  );

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />

      {/* Ambient background */}
      <Box className="ambient-bg">
        <Box className="ambient-blob ambient-blob-1" />
        <Box className="ambient-blob ambient-blob-2" />
        <Box className="ambient-blob ambient-blob-3" />
      </Box>

      {/* Header / Navbar */}
      <Box
        component="header"
        sx={{
          position: 'sticky',
          top: 0,
          zIndex: 100,
          backdropFilter: 'blur(24px)',
          WebkitBackdropFilter: 'blur(24px)',
          background: 'rgba(8, 12, 20, 0.85)',
          borderBottom: '1px solid rgba(59, 130, 246, 0.1)',
        }}
      >
        <Box
          sx={{
            maxWidth: 1440,
            mx: 'auto',
            px: { xs: 2, md: 4 },
            py: 2,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: 2,
          }}
        >
          {/* Logo */}
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.5, flexShrink: 0 }}>
            <Box
              sx={{
                width: 36,
                height: 36,
                borderRadius: '10px',
                background: 'linear-gradient(135deg, #2563EB 0%, #0EA5E9 100%)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                boxShadow: '0 0 20px rgba(37, 99, 235, 0.3)',
              }}
            >
              <AutoGraphIcon sx={{ color: 'white', fontSize: 20 }} />
            </Box>
            <Box>
              <Typography variant="h6" sx={{ fontWeight: 700, color: '#F1F5F9', lineHeight: 1.1, fontSize: '1rem' }}>
                Market Insights
              </Typography>
              <Typography variant="caption" sx={{ color: '#475569', fontSize: '0.65rem', textTransform: 'uppercase', letterSpacing: '0.08em' }}>
                AI-Powered
              </Typography>
            </Box>
          </Box>

          {/* Live indicator — uses className so keyframes live in globals.css */}
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
            {lastUpdated && (
              <Typography variant="caption" sx={{ color: '#475569', display: { xs: 'none', sm: 'block' } }}>
                {lastUpdated.toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', second: '2-digit' })}
              </Typography>
            )}
            <Box
              sx={{
                display: 'flex',
                alignItems: 'center',
                gap: 0.75,
                px: 1.5,
                py: 0.5,
                borderRadius: '20px',
                background: wsConnected ? 'rgba(16, 185, 129, 0.12)' : 'rgba(239, 68, 68, 0.12)',
                border: `1px solid ${wsConnected ? 'rgba(16, 185, 129, 0.25)' : 'rgba(239, 68, 68, 0.25)'}`,
              }}
            >
              {/* Dot uses CSS class — keyframe defined in globals.css */}
              <Box
                className={wsConnected ? 'ws-dot ws-dot--live' : 'ws-dot'}
                sx={{
                  width: 6,
                  height: 6,
                  borderRadius: '50%',
                  background: wsConnected ? '#10B981' : '#EF4444',
                  flexShrink: 0,
                }}
              />
              <Typography variant="caption" sx={{ color: wsConnected ? '#10B981' : '#EF4444', fontWeight: 600, fontSize: '0.72rem' }}>
                {wsConnected ? 'LIVE' : 'OFFLINE'}
              </Typography>
            </Box>
            <Tooltip title="Refresh data">
              <IconButton
                onClick={fetchStocks}
                size="small"
                aria-label="Refresh stock data"
                sx={{ color: '#475569', '&:hover': { color: '#3B82F6', background: 'rgba(59, 130, 246, 0.1)' }, borderRadius: '8px' }}
              >
                <RefreshIcon sx={{ fontSize: 18 }} />
              </IconButton>
            </Tooltip>
          </Box>
        </Box>
      </Box>

      {/* Main content */}
      <Box
        component="main"
        sx={{
          maxWidth: 1440,
          mx: 'auto',
          px: { xs: 2, md: 4 },
          py: { xs: 3, md: 5 },
          position: 'relative',
          zIndex: 1,
        }}
      >
        {/* Hero headline */}
        <Box sx={{ mb: 5 }}>
          <Typography
            variant="h3"
            component="h1"
            sx={{
              fontWeight: 800,
              fontSize: { xs: '1.8rem', sm: '2.2rem', md: '2.8rem' },
              letterSpacing: '-0.03em',
              color: '#F1F5F9',
              lineHeight: 1.15,
              mb: 1.5,
            }}
          >
            Indian Stock Market{' '}
            <Box
              component="span"
              sx={{
                background: 'linear-gradient(135deg, #2563EB 0%, #38BDF8 100%)',
                WebkitBackgroundClip: 'text',
                WebkitTextFillColor: 'transparent',
              }}
            >
              AI Insights
            </Box>
          </Typography>
          <Typography variant="body1" sx={{ color: '#64748B', maxWidth: 600 }}>
            Real-time technical analysis with AI-driven buy/sell signals for NSE &amp; BSE equities.
            Upload a chart image for instant AI pattern recognition.
          </Typography>
        </Box>

        {/* Env / fetch error */}
        {fetchError && (
          <Alert
            severity="error"
            sx={{ mb: 3, borderRadius: '12px' }}
            onClose={() => setFetchError(null)}
          >
            {fetchError}
          </Alert>
        )}

        {/* Market summary bar */}
        {!loading && stocks.length > 0 && <MarketSummaryBar stocks={stocks} />}

        {/* Controls row */}
        <Box
          sx={{
            display: 'flex',
            flexDirection: { xs: 'column', md: 'row' },
            gap: 2,
            mb: 3,
            alignItems: { md: 'center' },
          }}
        >
          <TextField
            placeholder="Search by name or symbol..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            size="small"
            fullWidth
            inputProps={{ 'aria-label': 'Search stocks' }}
            InputProps={{
              startAdornment: (
                <InputAdornment position="start">
                  <SearchIcon sx={{ color: '#475569', fontSize: 20 }} />
                </InputAdornment>
              ),
            }}
            sx={{ maxWidth: { md: 380 } }}
          />
          <Box sx={{ flex: 1 }} />
          <Button
            variant="contained"
            startIcon={<ImageSearchIcon />}
            onClick={() => router.push('/predict')}
            sx={{
              px: 3,
              py: 1.1,
              whiteSpace: 'nowrap',
              background: 'linear-gradient(135deg, #F97316 0%, #EA580C 100%)',
              boxShadow: '0 0 20px rgba(249, 115, 22, 0.25)',
              '&:hover': {
                background: 'linear-gradient(135deg, #FB923C 0%, #F97316 100%)',
                boxShadow: '0 0 30px rgba(249, 115, 22, 0.4)',
              },
            }}
          >
            AI Chart Predict
          </Button>
        </Box>

        {/* Prediction filter chips */}
        <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap', mb: 3, alignItems: 'center' }}>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.5, mr: 1, color: '#475569' }}>
            <FilterListIcon sx={{ fontSize: 16 }} />
            <Typography variant="caption" sx={{ fontSize: '0.75rem', color: '#475569', textTransform: 'uppercase', letterSpacing: '0.06em' }}>Signal:</Typography>
          </Box>
          {PREDICTION_FILTERS.map((pf) => (
            <Chip
              key={pf.value}
              label={pf.label}
              size="small"
              onClick={() => setPredictionFilter(pf.value)}
              aria-pressed={predictionFilter === pf.value}
              sx={{
                cursor: 'pointer',
                fontWeight: 600,
                fontSize: '0.75rem',
                borderRadius: '6px',
                transition: 'all 200ms ease',
                ...(predictionFilter === pf.value
                  ? {
                      background: pf.value === 'All' ? 'rgba(37, 99, 235, 0.25)' :
                        (pf.color === 'success' ? 'rgba(16, 185, 129, 0.2)' :
                        pf.color === 'error' ? 'rgba(239, 68, 68, 0.2)' : 'rgba(245, 158, 11, 0.2)'),
                      color: pf.value === 'All' ? '#3B82F6' :
                        (pf.color === 'success' ? '#34D399' :
                        pf.color === 'error' ? '#F87171' : '#FCD34D'),
                      border: `1px solid ${pf.value === 'All' ? 'rgba(59,130,246,0.4)' :
                        (pf.color === 'success' ? 'rgba(52,211,153,0.35)' :
                        pf.color === 'error' ? 'rgba(248,113,113,0.35)' : 'rgba(252,211,77,0.35)')}`,
                    }
                  : {
                      background: 'transparent',
                      color: '#64748B',
                      border: '1px solid rgba(59, 130, 246, 0.12)',
                      '&:hover': {
                        background: 'rgba(59, 130, 246, 0.08)',
                        borderColor: 'rgba(59, 130, 246, 0.25)',
                        color: '#94A3B8',
                      },
                    }),
              }}
            />
          ))}
        </Box>

        {/* Price filter chips */}
        <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap', mb: 4, alignItems: 'center' }}>
          <Typography variant="caption" sx={{ fontSize: '0.75rem', color: '#475569', textTransform: 'uppercase', letterSpacing: '0.06em', mr: 1 }}>Price:</Typography>
          {PRICE_FILTERS.map((pf) => (
            <Chip
              key={pf.value}
              label={pf.label}
              size="small"
              onClick={() => setPriceRange(pf.value)}
              aria-pressed={priceRange === pf.value}
              sx={{
                cursor: 'pointer',
                fontWeight: 500,
                fontSize: '0.72rem',
                borderRadius: '6px',
                transition: 'all 200ms ease',
                fontFamily: "'JetBrains Mono', monospace",
                ...(priceRange === pf.value
                  ? {
                      background: 'rgba(37, 99, 235, 0.2)',
                      color: '#3B82F6',
                      border: '1px solid rgba(59, 130, 246, 0.4)',
                    }
                  : {
                      background: 'transparent',
                      color: '#64748B',
                      border: '1px solid rgba(59, 130, 246, 0.1)',
                      '&:hover': { background: 'rgba(59,130,246,0.07)', color: '#94A3B8' },
                    }),
              }}
            />
          ))}
        </Box>

        {/* Stock Table */}
        <StockTable
          initialStocks={filteredByPrediction}
          loading={loading}
        />
      </Box>
    </ThemeProvider>
  );
}
