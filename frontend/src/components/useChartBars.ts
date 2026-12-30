import { useEffect, useMemo, useState } from 'react';
import { API_URL } from '@/lib/api';
import { chartBars, type HistoricalPoint, type Interval } from '@/types/chart';

interface HistoryState {
  url: string;
  data?: HistoricalPoint[];
  error?: boolean;
}

export function useChartBars(symbol: string, interval: Interval, daily: HistoricalPoint[]) {
  const [history, setHistory] = useState<HistoryState>();
  const [attempt, setAttempt] = useState(0);
  const url = interval === '1d' ? '' :
    API_URL + '/api/chart/' + encodeURIComponent(symbol) + '?interval=' + interval;

  useEffect(() => {
    if (!url) return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    const refresh = async () => {
      try {
        const response = await fetch(url, { signal: controller.signal, cache: 'no-store' });
        if (!response.ok) throw new Error('No chart data');
        const data = await response.json();
        if (!Array.isArray(data) || !data.length) throw new Error('No chart data');
        if (!controller.signal.aborted) setHistory({ url, data });
      } catch {
        if (!controller.signal.aborted) {
          setHistory(prev => ({ url, error: true, data: prev?.url === url ? prev.data : undefined }));
        }
      }
      if (!controller.signal.aborted) timer = setTimeout(refresh, /[mh]$/.test(interval) ? 60000 : 300000);
    };
    void refresh();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [url, interval, attempt]);

  const rows = !url ? daily : history?.url === url ? history.data : undefined;
  const bars = useMemo(() => rows ? chartBars(rows) : [], [rows]);
  return {
    bars, failed: history?.url === url && history.error,
    retry: () => { setHistory(undefined); setAttempt(value => value + 1); },
  };
}
