'use client';

import { useEffect, useState } from 'react';
import StockDetailClient, { StockDetailData } from '@/components/StockDetailClient';

interface StockDetailClientWrapperProps {
  symbol: string;
}

export default function StockDetailClientWrapper({ symbol }: StockDetailClientWrapperProps) {
  const [stock, setStock] = useState<StockDetailData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchStockDetail = async () => {
      setLoading(true);
      try {
        const res = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/api/stock-detail/${symbol}`);
        if (!res.ok) {
          throw new Error(`Failed to fetch stock detail: ${res.statusText}`);
        }
        const data = await res.json();
        setStock(data);
      } catch (error) {
        console.error(error);
        setStock(null);
      } finally {
        setLoading(false);
      }
    };

    fetchStockDetail();
  }, [symbol]);

  if (loading) {
    return <div>Loading...</div>;
  }

  return <StockDetailClient stock={stock} />;
}