import { useEffect, useMemo, useState } from 'react';
import { API_URL } from '@/lib/api';
import type { MarketStock } from '@/lib/marketSymbols';
import { chartBars, intervalLabels, intervals, type ChartState, type HistoricalPoint, type Interval, type IntervalForecast } from '@/types/chart';

interface HistoryState {
  url: string;
  bars?: HistoricalPoint[];
  forecast?: IntervalForecast | null;
  error?: boolean;
}

export function useChartBars(quote?: MarketStock | null, daily?: HistoricalPoint[]): ChartState {
  const [interval, setInterval] = useState<Interval>('1d');
  const [history, setHistory] = useState<HistoryState>();
  const [attempt, setAttempt] = useState(0);
  const symbol = quote?.symbol;
  const url = !symbol || interval === '1d' ? '' :
    API_URL + '/api/chart/' + encodeURIComponent(symbol) + '?interval=' + interval + '&include_forecast=true';

  useEffect(() => {
    const stored = localStorage.getItem('chart.interval');
    if (stored && Object.hasOwn(intervals, stored)) setInterval(stored as Interval);
  }, []);

  function selectInterval(value: Interval) {
    if (interval === value) return;
    setHistory(undefined);
    setInterval(value);
    localStorage.setItem('chart.interval', value);
  }

  useEffect(() => {
    setHistory(undefined);
    if (!url) return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    const refresh = async () => {
      try {
        const response = await fetch(url, { signal: controller.signal, cache: 'no-store' });
        if (!response.ok) throw new Error('No chart data');
        const data = await response.json();
        if (data.symbol !== symbol || data.interval !== interval || !Array.isArray(data.bars) || !data.bars.length
            || (data.forecast && data.forecast.interval !== interval)) throw new Error('Unexpected chart data');
        if (!controller.signal.aborted) setHistory({ url, bars: data.bars, forecast: data.forecast });
      } catch {
        if (!controller.signal.aborted) {
          setHistory(prev => ({ url, error: true, bars: prev?.url === url ? prev.bars : undefined }));
        }
      }
      if (!controller.signal.aborted) timer = setTimeout(refresh, /[mh]$/.test(interval) ? 60000 : 300000);
    };
    void refresh();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [url, symbol, interval, attempt]);

  const current = history?.url === url ? history : undefined;
  const rows = interval === '1d' ? daily : current?.bars;
  const bars = useMemo(() => rows ? chartBars(rows) : [], [rows]);
  const forecast = current?.forecast;
  const target = interval === '1d' ? quote?.predicted_price ?? undefined : forecast?.predicted_price;
  const horizon = (forecast?.horizon ?? 5) + ' x ' + intervalLabels[interval];
  const price = quote?.price;
  const change = target != null && price ? (target / price - 1) * 100 : undefined;
  let signal = interval === '1d' ? quote?.prediction : forecast?.prediction;
  // A live quote can exhaust the projected move, never reverse the model's direction.
  if (forecast && signal && change !== undefined) {
    const remaining = signal.endsWith('Buy') ? change : -change;
    if (remaining < forecast.threshold_pct) signal = 'Hold';
    else if (remaining < Math.max(3, 3 * forecast.threshold_pct)) signal = signal.replace(/^Strong /, '');
  }
  return {
    interval, selectInterval, bars, failed: !!current?.error,
    retry: () => { setHistory(undefined); setAttempt(value => value + 1); },
    signal: signal ?? (!current && interval !== '1d' ? 'Loading...' : 'Unavailable'),
    target, change, horizon, origin: forecast?.origin,
  };
}
