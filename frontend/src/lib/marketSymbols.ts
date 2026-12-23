export interface MarketSymbolLike {
  symbol: string;
}

export interface MarketStock extends MarketSymbolLike {
  name: string;
  price: number;
  change: number;
  prediction: string;
  experimental_signal?: 'Buy' | 'Sell' | null;
  experimental_cutoff?: number | null;
  predicted_price?: number | null;
  predicted_date?: string | null;
  predicted_change_pct?: number | null;
  news_sentiment?: number | null;
  news_matches?: number | null;
  snapshot_time?: number | null;
  price_date?: string | null;
  quote_time?: number | null;
  quote_open?: number | null;
  quote_high?: number | null;
  quote_low?: number | null;
}

// HTTP responses and reconnect snapshots can arrive after newer socket data.
export function latestStock(current: MarketStock | undefined, update: MarketStock) {
  if (!current) return update;
  if ((current.snapshot_time ?? 0) !== (update.snapshot_time ?? 0)) {
    return (current.snapshot_time ?? 0) > (update.snapshot_time ?? 0) ? current : update;
  }
  return (current.quote_time ?? 0) > (update.quote_time ?? 0) ? current : update;
}

export function priceSource(stock: MarketStock) {
  if (!stock.quote_time) return `Snapshot ${stock.price_date ?? ''}`.trim();
  const time = new Date(stock.quote_time).toLocaleString('en-IN', {
    timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short',
    hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false,
  });
  return `Quote ${time} IST`;
}

export function normaliseSymbol(symbol: string) {
  return symbol.trim().toUpperCase();
}

export function isDashboardMarketSymbol(symbol: string) {
  const normalised = normaliseSymbol(symbol);
  return normalised.endsWith('.NS') || normalised.endsWith('-USD') || normalised === 'GC=F';
}

export function displaySymbol(symbol: string) {
  const normalised = normaliseSymbol(symbol);
  if (normalised.endsWith('-USD')) return normalised.replace(/-USD$/, '');
  if (normalised === 'GC=F' || normalised === 'XAUUSD=X') return 'XAUUSD';
  return normalised.replace(/\.(NS|BO)$/, '');
}

export function marketLabel(symbol: string) {
  const normalised = normaliseSymbol(symbol);
  if (normalised.endsWith('.NS')) return 'NSE';
  if (normalised.endsWith('.BO')) return 'BSE';
  if (normalised.endsWith('-USD')) return 'Crypto';
  if (normalised === 'GC=F' || normalised === 'XAUUSD=X') return 'Gold';
  return 'Market';
}

export function uniqueDashboardSymbols<T extends MarketSymbolLike>(input: T[]): T[] {
  const unique = new Map<string, T>();

  input.forEach(item => {
    const symbol = normaliseSymbol(item.symbol);
    if (!isDashboardMarketSymbol(symbol)) return;
    const key = symbol.endsWith('.NS') ? symbol.replace(/\.NS$/, '') : symbol;
    unique.set(key, { ...item, symbol });
  });

  return Array.from(unique.values());
}

export function formatMarketPrice(symbol: string, value: unknown, digits = 2) {
  if (typeof value !== 'number' || !Number.isFinite(value)) return '—';

  const normalised = normaliseSymbol(symbol);
  const currency = normalised.endsWith('.NS') ? '₹' : '$';
  const precision = !normalised.endsWith('.NS') && Math.abs(value) < 1
    ? Math.max(digits, 4)
    : digits;

  return `${currency}${value.toFixed(precision)}`;
}
