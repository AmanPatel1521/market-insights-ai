'use client';

import dynamic from 'next/dynamic';
import { Suspense } from 'react';

// Dynamically import StockDetailClient with ssr: false
const DynamicStockDetailClient = dynamic(() => import('@/components/StockDetailClient'), { ssr: false });

import type { StockDetailData } from '@/components/StockDetailClient';

interface StockDetailClientWrapperProps {
  stock: StockDetailData | null; // Use a more specific type if available, or StockDetailData
  initialModelType: string;
}

export default function StockDetailClientWrapper({ stock, initialModelType }: StockDetailClientWrapperProps) {
  return (
    <Suspense fallback={<div>Loading client component...</div>}>
      <DynamicStockDetailClient stock={stock} initialModelType={initialModelType} />
    </Suspense>
  );
}