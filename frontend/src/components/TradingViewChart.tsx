'use client';

import dynamic from 'next/dynamic';
import type { ChartProps } from '@/types/chart';

export const TradingViewChart = dynamic<ChartProps>(() => import('./ChartWorkspace'), {
  ssr: false,
  loading: () => <div role="status" style={{ padding: 24 }}>Loading chart...</div>,
});
