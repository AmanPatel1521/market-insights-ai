'use client';

import { useEffect, useState } from "react";
import { ThemeProvider, CssBaseline, Button, TextField } from "@mui/material";
import theme from "@/components/theme";
import StockTable from "@/components/StockTable";
import { useRouter } from 'next/navigation';

interface Stock {
  symbol: string;
  name: string;
  price: number;
  change: number;
  prediction: string;
}

export default function HomePage() {
  const [stocks, setStocks] = useState<Stock[]>([]);
  const [loading, setLoading] = useState(true);
  const [priceRange, setPriceRange] = useState('All');
  const [searchQuery, setSearchQuery] = useState('');
  const router = useRouter();

  useEffect(() => {
    const fetchStocks = async () => {
      setLoading(true);
      let url = `${process.env.NEXT_PUBLIC_API_URL}/api/top-stocks`;
      if (searchQuery) {
        url = `${process.env.NEXT_PUBLIC_API_URL}/api/search-stocks?query=${searchQuery}`;
      } else if (priceRange !== 'All') {
        const [min, max] = priceRange.split('-');
        url = `${process.env.NEXT_PUBLIC_API_URL}/api/top-stocks?min_price=${min}&max_price=${max}`;
      }
      try {
        const res = await fetch(url, { cache: 'no-store' });
        const data = await res.json();
        setStocks(data);
      } catch (error) {
        console.error("Failed to fetch stocks:", error);
      } finally {
        setLoading(false);
      }
    };

    fetchStocks();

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

    ws.onmessage = (event) => {
      const updatedStocks = JSON.parse(event.data);
      setStocks((prevStocks) => {
        const newStocks = [...prevStocks];
        updatedStocks.forEach((updatedStock: Stock) => {
          const index = newStocks.findIndex((stock) => stock.symbol === updatedStock.symbol);
          if (index !== -1) {
            newStocks[index] = updatedStock;
          }
        });
        return newStocks;
      });
    };

    return () => {
      ws.close();
    };
  }, [priceRange, searchQuery]);

  const handleSearchChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    setSearchQuery(event.target.value);
  };

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <Button variant="contained" onClick={() => router.push('/predict')} sx={{ mb: 2 }}>
        Predict from Chart Image
      </Button>
      <TextField
        label="Search Stocks"
        variant="outlined"
        fullWidth
        value={searchQuery}
        onChange={handleSearchChange}
        sx={{ mb: 2 }}
      />
      <StockTable 
        initialStocks={stocks} 
        loading={loading}
        priceRange={priceRange}
        onPriceRangeChange={setPriceRange}
      />
    </ThemeProvider>
  );
}