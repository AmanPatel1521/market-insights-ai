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

interface StockWSContextValue {
  /** Whether the WebSocket is currently connected */
  connected: boolean;
  /** The most recent raw MessageEvent from the server, or null before first message */
  lastMessage: MessageEvent | null;
}

const StockWSContext = createContext<StockWSContextValue>({
  connected: false,
  lastMessage: null,
});

export function StockWSProvider({ children }: { children: ReactNode }) {
  const [connected, setConnected] = useState(false);
  const [lastMessage, setLastMessage] = useState<MessageEvent | null>(null);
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
          if (!unmounted) setLastMessage(event);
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
    <StockWSContext.Provider value={{ connected, lastMessage }}>
      {children}
    </StockWSContext.Provider>
  );
}

/** Access the shared WebSocket state from any client component */
export function useStockWS() {
  return useContext(StockWSContext);
}
