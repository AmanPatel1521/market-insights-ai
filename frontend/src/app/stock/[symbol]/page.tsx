import { Suspense } from 'react';
import StockDetailClientWrapper from './StockDetailClientWrapper';

import { Suspense } from 'react';
import StockDetailClientWrapper from './StockDetailClientWrapper';

async function getStockDetail(symbol: string) {
  try {
    const res = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/api/stock/${symbol}`, { cache: 'no-store' });
    if (!res.ok) {
      throw new Error(`HTTP error! status: ${res.status}`);
    }
    return await res.json();
  } catch (error) {
    console.error(`Could not fetch stock detail for ${symbol}:`, error);
    return null;
  }
}

export default async function StockDetailPage(props: {
  params: Promise<{ symbol: string }>
}) {
  const { symbol } = await props.params;
  const stock = await getStockDetail(symbol);

  return (
    <Suspense fallback={<div>Loading...</div>}>
      <StockDetailClientWrapper stock={stock} />
    </Suspense>
  );
}

export default async function StockDetailPage(props: {
  params: Promise<{ symbol: string }>
}) {
  const { symbol } = await props.params;
  const stock = await getStockDetail(symbol);

  return (
    <Suspense fallback={<div>Loading...</div>}>
      <StockDetailClientWrapper stock={stock} />
    </Suspense>
  );
}