"use client";

import {
  Container,
  Typography,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Paper,
  Select,
  MenuItem,
  FormControl,
  InputLabel,
  SelectChangeEvent,
  Box,
  Chip,
  CircularProgress,
} from "@mui/material";
import { useRouter } from 'next/navigation';
import { useState, useEffect } from 'react';

interface Stock {
  symbol: string;
  name: string;
  price: number;
  change: number;
  prediction: string;
  predicted_price?: number;
  predicted_date?: string;
}

interface StockTableProps {
  initialStocks: Stock[];
  loading: boolean;
  priceRange: string;
  onPriceRangeChange: (value: string) => void;
}

export default function StockTable({ initialStocks, loading, priceRange, onPriceRangeChange }: StockTableProps) {
  const router = useRouter();
  const [stocks, setStocks] = useState<Stock[]>(initialStocks);
  const [filter, setFilter] = useState('All');
  const [sort, setSort] = useState('prediction');

  useEffect(() => {
    setStocks(initialStocks);
  }, [initialStocks]);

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
      console.log("WebSocket connected");
    };

    ws.onmessage = (event) => {
      const updatedStocks: Stock[] = JSON.parse(event.data);
      setStocks((prevStocks) => {
        const newStocks = [...prevStocks];
        updatedStocks.forEach((updatedStock) => {
          const index = newStocks.findIndex((s) => s.symbol === updatedStock.symbol);
          if (index !== -1) {
            newStocks[index] = updatedStock;
          } else {
            // If a new stock appears that wasn't in initialStocks, add it
            newStocks.push(updatedStock);
          }
        });
        return newStocks;
      });
    };

    ws.onclose = () => {
      console.log("WebSocket disconnected");
    };

    ws.onerror = (error) => {
      console.error("WebSocket error:", error);
    };

    return () => {
      ws.close();
    };
  }, []); // Empty dependency array means this runs once on mount and cleans up on unmount

  const handleFilterChange = (event: SelectChangeEvent) => {
    setFilter(event.target.value);
  };

  const handleSortChange = (event: SelectChangeEvent) => {
    setSort(event.target.value);
  };

  const handleRowClick = (symbol: string) => {
    router.push(`/stock/${symbol}`);
  };

  const filteredStocks = stocks.filter(stock => filter === 'All' || stock.prediction === filter);

  const sortedStocks = filteredStocks.sort((a, b) => {
    if (sort === 'prediction') {
      const predictionOrder: { [key: string]: number } = { "Strong Buy": 5, "Buy": 4, "Hold": 3, "Sell": 2, "Strong Sell": 1 };
      return predictionOrder[b.prediction] - predictionOrder[a.prediction];
    } else if (sort === 'change_asc') {
      return a.change - b.change;
    } else if (sort === 'change_desc') {
      return b.change - a.change;
    } else if (sort === 'symbol_asc') {
      return a.symbol.localeCompare(b.symbol);
    } else if (sort === 'symbol_desc') {
      return b.symbol.localeCompare(a.symbol);
    }
    return 0;
  });

  const getPredictionChipColor = (prediction: string) => {
    if (prediction.includes('Buy')) return 'success';
    if (prediction.includes('Sell')) return 'error';
    return 'default';
  };

  return (
    <Container maxWidth="lg">
      <Typography variant="h4" component="h1" gutterBottom sx={{ color: 'primary.main', textAlign: 'center', mb: 4 }}>
        Market Insights
      </Typography>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', mb: 4 }}>
        <FormControl sx={{ minWidth: 200 }}>
          <InputLabel>Filter by Prediction</InputLabel>
          <Select value={filter} label="Filter by Prediction" onChange={handleFilterChange}>
            <MenuItem value="All">All</MenuItem>
            <MenuItem value="Strong Buy">Strong Buy</MenuItem>
            <MenuItem value="Buy">Buy</MenuItem>
            <MenuItem value="Hold">Hold</MenuItem>
            <MenuItem value="Sell">Sell</MenuItem>
            <MenuItem value="Strong Sell">Strong Sell</MenuItem>
          </Select>
        </FormControl>
        <FormControl sx={{ minWidth: 200 }}>
          <InputLabel>Sort by</InputLabel>
          <Select value={sort} label="Sort by" onChange={handleSortChange}>
            <MenuItem value="prediction">Prediction</MenuItem>
            <MenuItem value="change_desc">Change (%) - High to Low</MenuItem>
            <MenuItem value="change_asc">Change (%) - Low to High</MenuItem>
            <MenuItem value="symbol_asc">Symbol - A to Z</MenuItem>
            <MenuItem value="symbol_desc">Symbol - Z to A</MenuItem>
          </Select>
        </FormControl>
        <FormControl sx={{ minWidth: 200 }}>
          <InputLabel>Filter by Price Range</InputLabel>
          <Select value={priceRange} label="Filter by Price Range" onChange={(e) => onPriceRangeChange(e.target.value)}>
            <MenuItem value="All">All</MenuItem>
            <MenuItem value="0-100">0 - 100</MenuItem>
            <MenuItem value="101-200">101 - 200</MenuItem>
            <MenuItem value="201-300">201 - 300</MenuItem>
            <MenuItem value="301-400">301 - 400</MenuItem>
            <MenuItem value="401-500">401 - 500</MenuItem>
          </Select>
        </FormControl>
      </Box>
      <TableContainer component={Paper} sx={{ borderRadius: 2, boxShadow: 3 }}>
        <Table size="medium" aria-label="stock table">
          <TableHead sx={{ backgroundColor: 'background.paper' }}>
            <TableRow>
              <TableCell sx={{ fontWeight: 'bold' }}>Symbol</TableCell>
              <TableCell sx={{ fontWeight: 'bold' }}>Name</TableCell>
              <TableCell sx={{ fontWeight: 'bold' }}>Price</TableCell>
              <TableCell sx={{ fontWeight: 'bold' }}>Change (%)</TableCell>
              <TableCell sx={{ fontWeight: 'bold' }}>Prediction</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {loading ? (
              <TableRow>
                <TableCell colSpan={5} sx={{ textAlign: 'center' }}>
                  <CircularProgress />
                </TableCell>
              </TableRow>
            ) : (
              sortedStocks.map((stock) => (
                <TableRow
                  key={stock.symbol}
                  onClick={() => handleRowClick(stock.symbol)}
                  style={{ cursor: 'pointer' }}
                  hover
                  sx={{ '&:hover': { backgroundColor: 'action.hover' } }}
                >
                  <TableCell>{stock.symbol}</TableCell>
                  <TableCell>{stock.name}</TableCell>
                  <TableCell>₹{stock.price.toFixed(2)}</TableCell>
                  <TableCell sx={{ color: stock.change >= 0 ? 'success.main' : 'error.main', fontWeight: 'medium' }}>
                    {stock.price ? ((stock.change / (stock.price - stock.change)) * 100).toFixed(2) : '0.00'}
                  </TableCell>
                  <TableCell>
                    <Chip label={stock.prediction} color={getPredictionChipColor(stock.prediction)} size="small" />
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </TableContainer>
    </Container>
  );
}
