import type { KLineData, Period } from 'klinecharts';
import type { MarketStock } from '@/lib/marketSymbols';

export interface HistoricalPoint {
  date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  rsi?: number | null;
}

export interface ChartProps {
  history: HistoricalPoint[];
  quote: MarketStock;
  sma?: boolean;
  onSmaChange?: (next: boolean) => void;
  showMarkers?: boolean;
  height?: number;
}

export const intervals = {
  '1m': { type: 'minute', span: 1 },
  '5m': { type: 'minute', span: 5 },
  '15m': { type: 'minute', span: 15 },
  '30m': { type: 'minute', span: 30 },
  '1h': { type: 'hour', span: 1 },
  '1d': { type: 'day', span: 1 },
  '1wk': { type: 'week', span: 1 },
  '1mo': { type: 'month', span: 1 },
} as const satisfies Record<string, Period>;

export type Interval = keyof typeof intervals;

export function chartBars(history: HistoricalPoint[]): KLineData[] {
  return history.map(({ date, ...bar }) => ({ ...bar, timestamp: Date.parse(date) }));
}

// Daily OHLC fields are not intraday highs/lows. Never fabricate a new
// intraday bar from a single quote: fetch it from the provider instead.
export function liveBar(bar: KLineData, quote: MarketStock, interval: Interval): KLineData | null {
  if (interval === '1d') {
    if (!quote.price_date) return null;
    const timestamp = Date.parse(quote.price_date);
    if (!Number.isFinite(timestamp) || timestamp < bar.timestamp) return null;
    const previous = timestamp === bar.timestamp ? bar : undefined;
    const open = previous?.open ?? quote.quote_open ?? quote.price;
    return {
      ...previous, timestamp, open, close: quote.price,
      high: Math.max(open, previous?.high ?? open, quote.quote_high ?? open, quote.price),
      low: Math.min(open, previous?.low ?? open, quote.quote_low ?? open, quote.price),
    };
  }
  const { type, span } = intervals[interval];
  if (type !== 'minute' && type !== 'hour') return null;
  const age = (quote.quote_time ?? 0) - bar.timestamp;
  if (age < 0 || age >= span * (type === 'hour' ? 3600000 : 60000)) return null;
  return { ...bar, close: quote.price, high: Math.max(bar.high, quote.price), low: Math.min(bar.low, quote.price) };
}
