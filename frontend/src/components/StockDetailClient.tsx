'use client';

import { useState } from 'react';
import { Box, Typography, Paper, Chip, ListItemText, ListItemIcon, Container, ThemeProvider, Grid, Checkbox, FormControlLabel } from '@mui/material';
import { TrendingUp, ShowChart, Timeline } from '@mui/icons-material';
import { TradingViewChart } from './TradingViewChart';
import theme from './theme';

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

export default function StockDetailClient({ stock }: StockDetailClientProps) {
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

  const rsiData = stock.historical_data.map(data => ({ time: data.date, value: data.rsi })).filter(d => d.value);
  const macdData = stock.historical_data.map(data => ({ time: data.date, value: data.macd })).filter(d => d.value);
  const macdSignalData = stock.historical_data.map(data => ({ time: data.date, value: data.macd_signal })).filter(d => d.value);
  const sma20Data = stock.historical_data.map(data => ({ time: data.date, value: data.sma20 })).filter(d => d.value);
  const sma50Data = stock.historical_data.map(data => ({ time: data.date, value: data.sma50 })).filter(d => d.value);
  const sma200Data = stock.historical_data.map(data => ({ time: data.date, value: data.sma200 })).filter(d => d.value);
  const ema12Data = stock.historical_data.map(data => ({ time: data.date, value: data.ema12 })).filter(d => d.value);
  const ema26Data = stock.historical_data.map(data => ({ time: data.date, value: data.ema26 })).filter(d => d.value);
  const bbUpperData = stock.historical_data.map(data => ({ time: data.date, value: data.bb_upper })).filter(d => d.value);
  const bbMiddleData = stock.historical_data.map(data => ({ time: data.date, value: data.bb_middle })).filter(d => d.value);
  const bbLowerData = stock.historical_data.map(data => ({ time: data.date, value: data.bb_lower })).filter(d => d.value);
  const stochKData = stock.historical_data.map(data => ({ time: data.date, value: data.stoch_k })).filter(d => d.value);
  const stochDData = stock.historical_data.map(data => ({ time: data.date, value: data.stoch_d })).filter(d => d.value);
  const adxData = stock.historical_data.map(data => ({ time: data.date, value: data.adx })).filter(d => d.value);
  const cciData = stock.historical_data.map(data => ({ time: data.date, value: data.cci })).filter(d => d.value);
  const ichimokuAData = stock.historical_data.map(data => ({ time: data.date, value: data.ichimoku_a })).filter(d => d.value);
  const ichimokuBData = stock.historical_data.map(data => ({ time: data.date, value: data.ichimoku_b })).filter(d => d.value);
  const ichimokuBaseLineData = stock.historical_data.map(data => ({ time: data.date, value: data.ichimoku_base_line })).filter(d => d.value);
  const ichimokuConversionLineData = stock.historical_data.map(data => ({ time: data.date, value: data.ichimoku_conversion_line })).filter(d => d.value);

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