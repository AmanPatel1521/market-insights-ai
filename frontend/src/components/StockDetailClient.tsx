'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { Box, Typography, Paper, Chip, ListItemText, ListItemIcon, Container, ThemeProvider, Grid, FormControl, InputLabel, Select, MenuItem, SelectChangeEvent } from '@mui/material';
import { TrendingUp, ShowChart, Timeline } from '@mui/icons-material';
import { Chart } from 'react-chartjs-2';
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Title,
  Tooltip,
  Legend,
  TimeScale,
} from 'chart.js';
import { CandlestickController, CandlestickElement } from 'chartjs-chart-financial';
import { DateTime } from 'luxon';
import 'chartjs-adapter-luxon';

import theme from './theme';

import zoomPlugin from 'chartjs-plugin-zoom';
import annotationPlugin from 'chartjs-plugin-annotation';

ChartJS.register(
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Title,
  Tooltip,
  Legend,
  TimeScale,
  CandlestickController,
  CandlestickElement,
  zoomPlugin,
  annotationPlugin
);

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
  initialModelType: string;
}

export default function StockDetailClient({ stock, initialModelType }: StockDetailClientProps) {
  const [selectedModel, setSelectedModel] = useState(initialModelType);
  const router = useRouter();

  if (!stock) {
    return (
      <ThemeProvider theme={theme}>
        <Container maxWidth="lg" sx={{ display: 'flex', justifyContent: 'center', alignItems: 'center', height: '100vh' }}>
          <Typography variant="h4" color="error">Stock not found</Typography>
        </Container>
      </ThemeProvider>
    );
  }

  const handleModelChange = (event: SelectChangeEvent) => {
    const newModel = event.target.value;
    setSelectedModel(newModel);
    router.push(`/stock/${stock.symbol}?model_type=${newModel}`);
  };

  const sixMonthsAgo = DateTime.now().minus({ months: 6 });
  const filteredData = stock.historical_data.filter(data => DateTime.fromISO(data.date) >= sixMonthsAgo);

  const chartData = {
    datasets: [
      {
        label: 'OHLC',
        data: filteredData.map(data => ({
          x: DateTime.fromISO(data.date).valueOf(),
          o: data.open,
          h: data.high,
          l: data.low,
          c: data.close,
        })),
        borderColor: '#90caf9',
        borderWidth: 1,
      },
    ],
  };

  const chartOptions: import('chart.js').ChartOptions = {
    responsive: true,
    maintainAspectRatio: false,
    scales: {
      x: {
        type: 'time' as const,
        time: {
          unit: 'day' as const,
        },
        grid: {
          color: 'rgba(255, 255, 255, 0.1)',
        },
        ticks: {
          color: '#fff',
        },
      },
      y: {
        grid: {
          color: 'rgba(255, 255, 255, 0.1)',
        },
        ticks: {
          color: '#fff',
        },
      },
    },
    plugins: {
      legend: {
        display: false,
      },
      title: {
        display: true,
        text: `${stock.name} Candlestick Chart`,
        color: '#fff',
        font: {
          size: 18,
        },
      },
      zoom: {
        pan: {
          enabled: true,
          mode: 'x' as const,
        },
        zoom: {
          wheel: {
            enabled: true,
          },
          pinch: {
            enabled: true
          },
          mode: 'x' as const,
        }
      }
    },
  };

    // if (stock.prediction && stock.prediction.includes('Buy') && stock.predicted_price) {
  //   if (!chartOptions.plugins) {
  //     chartOptions.plugins = {};
  //   }
  //   chartOptions.plugins.annotation = {
  //     annotations: {
  //       exit: {
  //         type: 'line',
  //         yMin: stock.predicted_price,
  //         yMax: stock.predicted_price,
  //         borderColor: 'rgb(75, 192, 192)',
  //         borderWidth: 2,
  //         label: {
  //           display: true,
  //           position: 'end',
  //           backgroundColor: 'rgba(75, 192, 192, 0.25)'
  //         }
  //       }
  //     }
  //   };
  // }

  return (
    <ThemeProvider theme={theme}>
      <Box sx={{ p: 3, backgroundColor: 'background.default', minHeight: '100vh' }}>
        <Typography variant="h4" component="h1" gutterBottom sx={{ color: 'primary.main' }}>
          {stock.name} ({stock.symbol})
        </Typography>
        <FormControl fullWidth sx={{ mb: 2 }}>
          <InputLabel id="model-select-label">Prediction Model</InputLabel>
          <Select
            labelId="model-select-label"
            id="model-select"
            value={selectedModel}
            label="Prediction Model"
            onChange={handleModelChange}
          >
            <MenuItem value="random_forest">Random Forest</MenuItem>
            <MenuItem value="lstm">LSTM</MenuItem>
          </Select>
        </FormControl>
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
            {stock.prediction && stock.predicted_price && (
              <Typography variant="h6" gutterBottom sx={{ color: 'secondary.main', mb: 2 }}>
                Entry Price: ₹{stock.price.toFixed(2)}
              </Typography>
            )}
            <Box sx={{ height: 400 }}>
              <Chart type="candlestick" data={chartData} options={chartOptions} />
            </Box>
          </Paper>
        </Box>
      </Box>
    </ThemeProvider>
  );
}