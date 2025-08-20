import { Suspense } from 'react';
import StockDetailClientWrapper from './StockDetailClientWrapper';

async function getStockDetail(symbol: string, model_type: string = 'random_forest') {
  try {
    const res = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/api/stock/${symbol}?model_type=${model_type}`, { cache: 'no-store' });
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
  params: Promise<{ symbol: string, model_type?: string }>
}) {
  const { symbol, model_type } = await props.params;
  const stock = await getStockDetail(symbol, model_type);

  return (
    <Suspense fallback={<div>Loading...</div>}>
      <StockDetailClientWrapper stock={stock} initialModelType={model_type || 'random_forest'} />
    </Suspense>
  );
}