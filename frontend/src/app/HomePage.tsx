'use client';

import { useEffect, useState } from "react";
import { Box, CircularProgress, ThemeProvider, CssBaseline, Button } from "@mui/material";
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
  const router = useRouter();

  useEffect(() => {
    const fetchStocks = async () => {
      setLoading(true);
      let url = `${process.env.NEXT_PUBLIC_API_URL}/api/top-10-stocks`;
      if (priceRange !== 'All') {
        const [min, max] = priceRange.split('-');
        url += `?min_price=${min}&max_price=${max}`;
      }
      try {
        const res = await fetch(url);
        const data = await res.json();
        setStocks(data);
      } catch (error) {
        console.error("Failed to fetch stocks:", error);
      } finally {
        setLoading(false);
      }
    };

    fetchStocks();
  }, [priceRange]);

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <Button variant="contained" onClick={() => router.push('/predict')} sx={{ mb: 2 }}>
        Predict from Chart Image
      </Button>
      <StockTable 
        initialStocks={stocks} 
        loading={loading}
        priceRange={priceRange}
        onPriceRangeChange={setPriceRange}
      />
    </ThemeProvider>
  );
}