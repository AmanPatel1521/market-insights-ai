import { Suspense } from 'react';
import type { Metadata } from 'next';
import StockDetailClientWrapper from './StockDetailClientWrapper';
import { displaySymbol } from '@/lib/marketSymbols';

import { API_URL } from '@/lib/api';

// App Router params retain escapes for symbols like GC=F and M&M.NS.
function routeSymbol(segment: string) {
  try { return decodeURIComponent(segment); } catch { return segment; }
}

async function getStockDetail(symbol: string) {
  try {
    const base = process.env.BACKEND_URL?.replace(/\/+$/, '') || API_URL;
    const res = await fetch(`${base}/api/stock/${encodeURIComponent(symbol)}`, {
      cache: 'no-store',
    });
    if (!res.ok) return null;
    return await res.json();
  } catch (error) {
    console.error(`Could not fetch stock detail for ${symbol}:`, error);
    return null;
  }
}

export async function generateMetadata(props: { params: Promise<{ symbol: string }> }): Promise<Metadata> {
  const { symbol } = await props.params;
  const clean = displaySymbol(routeSymbol(symbol));
  return {
    title: `${clean} — Market Analysis`,
    description: `AI-powered technical analysis and price prediction for ${clean}`,
  };
}

function LoadingFallback() {
  return (
    <div
      style={{
        minHeight: '100vh',
        background: '#080C14',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        color: '#3B82F6',
        fontFamily: "'Inter', sans-serif",
      }}
    >
      <div style={{ textAlign: 'center' }}>
        <div
          style={{
            width: 48,
            height: 48,
            border: '3px solid rgba(59, 130, 246, 0.15)',
            borderTopColor: '#3B82F6',
            borderRadius: '50%',
            animation: 'spin 1s linear infinite',
            margin: '0 auto 16px',
          }}
        />
        <p style={{ color: '#475569', fontSize: '0.875rem' }}>Loading stock data…</p>
        <style>{`@keyframes spin { to { transform: rotate(360deg); } }`}</style>
      </div>
    </div>
  );
}

export default async function StockDetailPage(props: {
  params: Promise<{ symbol: string }>;
}) {
  const { symbol } = await props.params;
  const stock = await getStockDetail(routeSymbol(symbol));

  return (
    <Suspense fallback={<LoadingFallback />}>
      <StockDetailClientWrapper stock={stock} />
    </Suspense>
  );
}
