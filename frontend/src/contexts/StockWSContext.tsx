'use client';

/**
 * StockWSContext — single WebSocket connection shared across the entire app.
 *
 * Previously HomePage, StockTable, and StockDetailClient each opened their own
 * /ws/stock-updates connection, tripling server load and causing race conditions.
 * This context lifts the socket to the root layout and shares it via a hook.
 */

import {
  createContext,
  useContext,
  useEffect,
  useRef,
  useState,
  ReactNode,
} from 'react';
import { latestStock, MarketStock, uniqueDashboardSymbols } from '@/lib/marketSymbols';

interface StockWSContextValue {
  /** Whether the WebSocket is currently connected */
  connected: boolean;
  quotes: ReadonlyMap<string, MarketStock>;
}

const StockWSContext = createContext<StockWSContextValue>({
  connected: false,
  quotes: new Map(),
});

export function StockWSProvider({ children }: { children: ReactNode }) {
  const [connected, setConnected] = useState(false);
  const [quotes, setQuotes] = useState(new Map<string, MarketStock>());
  const retryTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const wsRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000';

    let unmounted = false;

    const connect = () => {
      if (unmounted) return;
      try {
        const { protocol, host } = new URL(apiUrl);
        const wsUrl = `${protocol === 'https:' ? 'wss:' : 'ws:'}//${host}/ws/stock-updates`;
        const ws = new WebSocket(wsUrl);
        wsRef.current = ws;

        ws.onopen = () => { if (!unmounted) setConnected(true); };
        ws.onclose = () => {
          if (unmounted) return;
          setConnected(false);
          // Exponential-ish backoff capped at 10s
          retryTimer.current = setTimeout(connect, 5000);
        };
        ws.onerror = () => {
          if (!unmounted) setConnected(false);
        };
        ws.onmessage = (event) => {
          if (unmounted || wsRef.current !== ws) return;
          try {
            const rows = uniqueDashboardSymbols(JSON.parse(event.data) as MarketStock[]);
            setQuotes(previous => {
              const next = new Map(previous);
              for (const row of rows) next.set(row.symbol, latestStock(next.get(row.symbol), row));
              return next;
            });
          } catch (err) {
            console.error('[StockWS] Invalid update', err);
          }
        };
      } catch (err) {
        console.error('[StockWS] Failed to construct WebSocket URL:', err);
      }
    };

    connect();

    return () => {
      unmounted = true;
      if (retryTimer.current) clearTimeout(retryTimer.current);
      wsRef.current?.close();
    };
  }, []); // Runs once on mount — single connection for the app lifetime

  return (
    <StockWSContext.Provider value={{ connected, quotes }}>
      {children}
    </StockWSContext.Provider>
  );
}

/** Access the shared WebSocket state from any client component */
export function useStockWS() {
  return useContext(StockWSContext);
}
