'use client';

import { useState, useEffect } from 'react';
import { Box, Typography, Paper, Chip, ListItemText, ListItemIcon, Container, ThemeProvider, Grid, Checkbox, FormControlLabel } from '@mui/material';
import { TrendingUp, ShowChart, Timeline } from '@mui/icons-material';
import { TradingViewChart } from './TradingViewChart';
import theme from './theme';
import { ChartData, CandlestickData } from '../types/chart';

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const AnyGrid = Grid as any;

interface HistoricalDataPoint {
  date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  rsi?: number;
  macd?: number;
  macd_signal?: number;
  sma20?: number;
  sma50?: number;
  ema12?: number;
  ema26?: number;
  bb_upper?: number;
  bb_middle?: number;
  bb_lower?: number;
  stoch_k?: number;
  stoch_d?: number;
  sma200?: number;
  adx?: number;
  cci?: number;
  ichimoku_a?: number;
  ichimoku_b?: number;
  ichimoku_base_line?: number;
  ichimoku_conversion_line?: number;
}

export interface StockDetailData {
  symbol: string;
  name: string;
  price: number;
  change: number;
  prediction: string;
  predicted_price?: number;
  predicted_date?: string;
  historical_data: HistoricalDataPoint[];
}

interface StockDetailClientProps {
  stock: StockDetailData | null;
}

export default function StockDetailClient({ stock: initialStock }: StockDetailClientProps) {
  const [stock, setStock] = useState<StockDetailData | null>(initialStock);
  const [visibleIndicators, setVisibleIndicators] = useState({
    rsi: false,
    macd: false,
    sma: false,
    ema: false,
    bb: false,
    stoch: false,
    adx: false,
    cci: false,
    ichimoku: false,
  });

  useEffect(() => {
    setStock(initialStock);
  }, [initialStock]);

  useEffect(() => {
    const getWebSocketUrl = () => {
      const apiUrl = process.env.NEXT_PUBLIC_API_URL;
      if (!apiUrl) {
        console.error("NEXT_PUBLIC_API_URL is not defined");
        return '';
      }
      // Create a URL object to easily parse the protocol and hostname
      const url = new URL(apiUrl);
      const protocol = url.protocol === 'https:' ? 'wss:' : 'ws:';
      return `${protocol}//${url.host}/ws/stock-updates`;
    };

    const wsUrl = getWebSocketUrl();
    if (!wsUrl) {
      console.error("WebSocket URL could not be constructed");
      return;
    }
    const ws = new WebSocket(wsUrl);

    ws.onopen = () => {
      console.log("WebSocket connected from StockDetailClient");
    };

    ws.onmessage = (event) => {
      console.log("WebSocket message received:", event.data);
      const updatedStocks: StockDetailData[] = JSON.parse(event.data);
      updatedStocks.forEach((updatedStock) => {
        if (stock && updatedStock.symbol === stock.symbol) {
          setStock(updatedStock);
        }
      });
    };

    ws.onclose = () => {
      console.log("WebSocket disconnected from StockDetailClient");
    };

    ws.onerror = (error) => {
      console.error("WebSocket error from StockDetailClient:", error);
    };

    return () => {
      ws.close();
    };
  }, []); // Empty dependency array means this runs once on mount and cleans up on unmount

  if (!stock) {
    return (
      <ThemeProvider theme={theme}>
        <Container maxWidth="lg" sx={{ display: 'flex', justifyContent: 'center', alignItems: 'center', height: '100vh' }}>
          <Typography variant="h4" color="error">Stock not found</Typography>
        </Container>
      </ThemeProvider>
    );
  }

  const handleIndicatorChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    setVisibleIndicators({
      ...visibleIndicators,
      [event.target.name]: event.target.checked,
    });
  };

  const ohlcData = stock.historical_data.map(data => ({
    time: data.date,
    open: data.open,
    high: data.high,
    low: data.low,
    close: data.close,
  }));

  const rsiData = stock.historical_data.reduce<ChartData[]>((acc, data) => {
    if (data.rsi) {
      acc.push({ time: data.date, value: data.rsi });
    }
    return acc;
  }, []);
  const macdData = stock.historical_data.reduce<ChartData[]>((acc, data) => {
    if (data.macd) {
      acc.push({ time: data.date, value: data.macd });
    }
    return acc;
  }, []);
  const macdSignalData = stock.historical_data.reduce<ChartData[]>((acc, data) => {
    if (data.macd_signal) {
      acc.push({ time: data.date, value: data.macd_signal });
    }
    return acc;
  }, []);
  const sma20Data = stock.historical_data.reduce<ChartData[]>((acc, data) => {
    if (data.sma20) {
      acc.push({ time: data.date, value: data.sma20 });
    }
    return acc;
  }, []);
  const sma50Data = stock.historical_data.reduce<ChartData[]>((acc, data) => {
    if (data.sma50) {
      acc.push({ time: data.date, value: data.sma50 });
    }
    return acc;
  }, []);
  const sma200Data = stock.historical_data.reduce<ChartData[]>((acc, data) => {
    if (data.sma200) {
      acc.push({ time: data.date, value: data.sma200 });
    }
    return acc;
  }, []);
  const ema12Data = stock.historical_data.reduce<ChartData[]>((acc, data) => {
    if (data.ema12) {
      acc.push({ time: data.date, value: data.ema12 });
    }
    return acc;
  }, []);
  const ema26Data = stock.historical_data.reduce<ChartData[]>((acc, data) => {
    if (data.ema26) {
      acc.push({ time: data.date, value: data.ema26 });
    }
    return acc;
  }, []);
  const bbUpperData = stock.historical_data.reduce<ChartData[]>((acc, data) => {
    if (data.bb_upper) {
      acc.push({ time: data.date, value: data.bb_upper });
    }
    return acc;
  }, []);
  const bbMiddleData = stock.historical_data.reduce<ChartData[]>((acc, data) => {
    if (data.bb_middle) {
      acc.push({ time: data.date, value: data.bb_middle });
    }
    return acc;
  }, []);
  const bbLowerData = stock.historical_data.reduce<ChartData[]>((acc, data) => {
    if (data.bb_lower) {
      acc.push({ time: data.date, value: data.bb_lower });
    }
    return acc;
  }, []);
  const stochKData = stock.historical_data.reduce<ChartData[]>((acc, data) => {
    if (data.stoch_k) {
      acc.push({ time: data.date, value: data.stoch_k });
    }
    return acc;
  }, []);
  const stochDData = stock.historical_data.reduce<ChartData[]>((acc, data) => {
    if (data.stoch_d) {
      acc.push({ time: data.date, value: data.stoch_d });
    }
    return acc;
  }, []);
  const adxData = stock.historical_data.reduce<ChartData[]>((acc, data) => {
    if (data.adx) {
      acc.push({ time: data.date, value: data.adx });
    }
    return acc;
  }, []);
  const cciData = stock.historical_data.reduce<ChartData[]>((acc, data) => {
    if (data.cci) {
      acc.push({ time: data.date, value: data.cci });
    }
    return acc;
  }, []);
  const ichimokuAData = stock.historical_data.reduce<ChartData[]>((acc, data) => {
    if (data.ichimoku_a) {
      acc.push({ time: data.date, value: data.ichimoku_a });
    }
    return acc;
  }, []);
  const ichimokuBData = stock.historical_data.reduce<ChartData[]>((acc, data) => {
    if (data.ichimoku_b) {
      acc.push({ time: data.date, value: data.ichimoku_b });
    }
    return acc;
  }, []);
  const ichimokuBaseLineData = stock.historical_data.reduce<ChartData[]>((acc, data) => {
    if (data.ichimoku_base_line) {
      acc.push({ time: data.date, value: data.ichimoku_base_line });
    }
    return acc;
  }, []);
  const ichimokuConversionLineData = stock.historical_data.reduce<ChartData[]>((acc, data) => {
    if (data.ichimoku_conversion_line) {
      acc.push({ time: data.date, value: data.ichimoku_conversion_line });
    }
    return acc;
  }, []);

  return (
    <ThemeProvider theme={theme}>
      <Box sx={{ p: 3, backgroundColor: 'background.default', minHeight: '100vh' }}>
        <Typography variant="h4" component="h1" gutterBottom sx={{ color: 'primary.main' }}>
          {stock.name} ({stock.symbol})
        </Typography>
        <AnyGrid container spacing={3}>
          <AnyGrid xs={12} md={6}>
            <Paper elevation={3} sx={{ p: 2, backgroundColor: 'background.paper' }}>
              <Typography variant="h6" gutterBottom sx={{ color: 'secondary.main' }}>Current Data</Typography>
              <AnyGrid container spacing={2}>
                <AnyGrid xs={12} sm={4}>
                  <Box sx={{ display: 'flex', alignItems: 'center' }}>
                    <ListItemIcon sx={{ minWidth: 40, color: stock.change >= 0 ? 'success.main' : 'error.main' }}>
                      <TrendingUp />
                    </ListItemIcon>
                    <ListItemText primary="Price" secondary={`₹${stock.price.toFixed(2)}`} />
                  </Box>
                </AnyGrid>
                <AnyGrid xs={12} sm={4}>
                  <Box sx={{ display: 'flex', alignItems: 'center' }}>
                    <ListItemIcon sx={{ minWidth: 40, color: stock.change >= 0 ? 'success.main' : 'error.main' }}>
                      <ShowChart />
                    </ListItemIcon>
                    <ListItemText primary="Change" secondary={`${stock.price ? ((stock.change / (stock.price - stock.change)) * 100).toFixed(2) : '0.00'}%`} />
                  </Box>
                </AnyGrid>
                <AnyGrid xs={12} sm={4}>
                  <Box sx={{ display: 'flex', alignItems: 'center' }}>
                    <ListItemIcon sx={{ minWidth: 40, color: 'info.main' }}>
                      <Timeline />
                    </ListItemIcon>
                    <Chip
                      label={stock.prediction}
                      color={stock.prediction.includes('Buy') ? 'success' : 'error'}
                      size="medium"
                    />
                  </Box>
                </AnyGrid>
              </AnyGrid>
            </Paper>
          </AnyGrid>
          <AnyGrid xs={12} md={6}>
            <Paper elevation={3} sx={{ p: 2, backgroundColor: 'background.paper' }}>
              <Typography variant="h6" gutterBottom sx={{ color: 'secondary.main' }}>Price Prediction</Typography>
              <Box sx={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', height: '100%' }}>
                <Typography variant="h3" component="p" sx={{ color: stock.predicted_price && stock.predicted_price > stock.price ? 'success.main' : 'error.main' }}>
                  {stock.predicted_price ? `₹${stock.predicted_price.toFixed(2)}` : 'N/A'}
                </Typography>
                <Typography variant="body1" color="text.secondary">
                  {stock.predicted_date ? `by ${stock.predicted_date}` : ''}
                </Typography>
              </Box>
            </Paper>
          </AnyGrid>
        </AnyGrid>
        <Box sx={{ mt: 3 }}>
          <Paper elevation={3} sx={{ p: 2, backgroundColor: 'background.paper', minHeight: 450 }}>
            <Box>
              <FormControlLabel control={<Checkbox name="rsi" checked={visibleIndicators.rsi} onChange={handleIndicatorChange} />} label="RSI" />
              <FormControlLabel control={<Checkbox name="macd" checked={visibleIndicators.macd} onChange={handleIndicatorChange} />} label="MACD" />
              <FormControlLabel control={<Checkbox name="sma" checked={visibleIndicators.sma} onChange={handleIndicatorChange} />} label="SMA" />
              <FormControlLabel control={<Checkbox name="ema" checked={visibleIndicators.ema} onChange={handleIndicatorChange} />} label="EMA" />
              <FormControlLabel control={<Checkbox name="bb" checked={visibleIndicators.bb} onChange={handleIndicatorChange} />} label="Bollinger Bands" />
              <FormControlLabel control={<Checkbox name="stoch" checked={visibleIndicators.stoch} onChange={handleIndicatorChange} />} label="Stochastic" />
              <FormControlLabel control={<Checkbox name="adx" checked={visibleIndicators.adx} onChange={handleIndicatorChange} />} label="ADX" />
              <FormControlLabel control={<Checkbox name="cci" checked={visibleIndicators.cci} onChange={handleIndicatorChange} />} label="CCI" />
              <FormControlLabel control={<Checkbox name="ichimoku" checked={visibleIndicators.ichimoku} onChange={handleIndicatorChange} />} label="Ichimoku" />
            </Box>
            <TradingViewChart
              data={ohlcData}
              rsiData={rsiData}
              macdData={macdData}
              macdSignalData={macdSignalData}
              sma20Data={sma20Data}
              sma50Data={sma50Data}
              sma200Data={sma200Data}
              ema12Data={ema12Data}
              ema26Data={ema26Data}
              bbUpperData={bbUpperData}
              bbMiddleData={bbMiddleData}
              bbLowerData={bbLowerData}
              stochKData={stochKData}
              stochDData={stochDData}
              adxData={adxData}
              cciData={cciData}
              ichimokuAData={ichimokuAData}
              ichimokuBData={ichimokuBData}
              ichimokuBaseLineData={ichimokuBaseLineData}
              ichimokuConversionLineData={ichimokuConversionLineData}
              visibleIndicators={visibleIndicators}
            />
          </Paper>
        </Box>
      </Box>
    </ThemeProvider>
  );
}