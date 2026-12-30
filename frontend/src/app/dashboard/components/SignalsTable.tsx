'use client';
import { useMemo, useState } from 'react';
import type { Stock } from '../DashboardClient';
import { displaySymbol, formatMarketPrice, marketLabel } from '@/lib/marketSymbols';

const PRED_ORDER: Record<string, number> = { 'Strong Buy': 2, 'Buy': 1, 'Hold': 0, 'Sell': 1, 'Strong Sell': 2 };
const SIGNAL_FILTERS = ['All', 'Strong Buy', 'Buy', 'Hold', 'Sell', 'Strong Sell'] as const;
const ROW_LIMITS = [
  { label: '12 rows', value: '12' },
  { label: '25 rows', value: '25' },
  { label: '50 rows', value: '50' },
  { label: 'All rows', value: 'all' },
] as const;

type SignalFilter = typeof SIGNAL_FILTERS[number];
type RowLimit = typeof ROW_LIMITS[number]['value'];

function predColor(p: string) {
  if (p.includes('Buy')) return '#10B981';
  if (p === 'Hold') return '#F59E0B';
  return '#EF4444';
}

function safeNumber(value: unknown) {
  return typeof value === 'number' && Number.isFinite(value) ? value : null;
}

function changePercent(stock: Stock) {
  const price = safeNumber(stock.price);
  const change = safeNumber(stock.change);
  if (price === null || change === null) return null;
  const previousPrice = price - change;
  if (!Number.isFinite(previousPrice) || previousPrice === 0) return null;
  return (change / previousPrice) * 100;
}

function targetPercent(stock: Stock) {
  const explicitPct = safeNumber(stock.predicted_change_pct);
  if (explicitPct !== null) return explicitPct;
  const target = safeNumber(stock.predicted_price);
  const price = safeNumber(stock.price);
  if (target === null || price === null || price === 0) return null;
  return ((target - price) / price) * 100;
}

const selectStyle = {
  background: 'rgba(255,255,255,0.05)',
  border: '1px solid rgba(59,130,246,0.18)',
  borderRadius: 8,
  color: '#CBD5E1',
  fontSize: 12,
  fontWeight: 600,
  height: 32,
  outline: 'none',
  padding: '0 10px',
};

export default function SignalsTable({ stocks, selected, onSelect, view, loading }: { stocks: Stock[]; selected: Stock | null; onSelect: (s: Stock) => void; view: string; loading: boolean }) {
  const [signalFilter, setSignalFilter] = useState<SignalFilter>('All');
  const [rowLimit, setRowLimit] = useState<RowLimit>('12');

  const symbolOptions = useMemo(
    () => [...stocks].sort((a, b) => a.symbol.localeCompare(b.symbol)),
    [stocks],
  );

  const filtered = useMemo(() => {
    const filteredStocks = signalFilter === 'All'
      ? [...stocks]
      : stocks.filter(s => s.prediction === signalFilter);

    if (view === 'analytics') return filteredStocks;
    filteredStocks.sort((a, b) => {
      const signalDiff = (PRED_ORDER[b.prediction] ?? 0) - (PRED_ORDER[a.prediction] ?? 0);
      if (signalDiff !== 0) return signalDiff;
      return Math.abs(targetPercent(b) ?? changePercent(b) ?? 0) - Math.abs(targetPercent(a) ?? changePercent(a) ?? 0);
    });

    return filteredStocks;
  }, [signalFilter, stocks, view]);

  const displayed = useMemo(() => (
    rowLimit === 'all' ? filtered : filtered.slice(0, Number(rowLimit))
  ), [filtered, rowLimit]);

  const selectedSymbol = selected && symbolOptions.some(s => s.symbol === selected.symbol) ? selected.symbol : '';

  const cols = ['TICKER', 'NAME', 'PRICE', 'CHANGE', 'SIGNAL', 'TARGET', 'STATUS'];

  return (
    <div style={{ background: '#0D1526', border: '1px solid rgba(59,130,246,0.12)', borderRadius: 14, overflow: 'hidden' }}>
      <div style={{ padding: '14px 18px', borderBottom: '1px solid rgba(59,130,246,0.08)', display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12, flexWrap: 'wrap' }}>
        <div>
          <span style={{ fontSize: 11, fontWeight: 700, color: '#94A3B8', textTransform: 'uppercase' }}>{view === 'analytics' ? 'Largest daily moves' : 'Daily AI Trade Signals'}</span>
          <span style={{ marginLeft: 10, fontSize: 11, color: '#475569', fontFamily: 'JetBrains Mono,monospace' }}>
            {displayed.length} / {filtered.length} symbols
          </span>
        </div>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', justifyContent: 'flex-end' }}>
          <select
            aria-label="Select signal symbol"
            data-testid="signals-symbol-select"
            value={selectedSymbol}
            onChange={e => {
              const next = stocks.find(s => s.symbol === e.target.value);
              if (next) onSelect(next);
            }}
            style={{ ...selectStyle, minWidth: 140, maxWidth:'100%' }}
          >
            <option value="" disabled>Symbol</option>
            {symbolOptions.map(s => (
              <option key={s.symbol} value={s.symbol}>{displaySymbol(s.symbol)} · {s.prediction}</option>
            ))}
          </select>
          <select
            aria-label="Filter trade signals"
            data-testid="signals-filter-select"
            value={signalFilter}
            onChange={e => setSignalFilter(e.target.value as SignalFilter)}
            style={selectStyle}
          >
            {SIGNAL_FILTERS.map(filter => <option key={filter} value={filter}>{filter}</option>)}
          </select>
          <select
            aria-label="Rows to display"
            data-testid="signals-row-limit-select"
            value={rowLimit}
            onChange={e => setRowLimit(e.target.value as RowLimit)}
            style={selectStyle}
          >
            {ROW_LIMITS.map(limit => <option key={limit.value} value={limit.value}>{limit.label}</option>)}
          </select>
        </div>
      </div>
      <div style={{ overflowX: 'auto' }}>
        <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12 }}>
          <thead>
            <tr style={{ borderBottom: '1px solid rgba(59,130,246,0.08)' }}>
              {cols.map(c => (
                <th key={c} style={{ padding: '10px 16px', textAlign: 'left', color: '#475569', fontWeight: 600, fontSize: 11, letterSpacing: '0.06em', whiteSpace: 'nowrap' }}>{c}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {displayed.length === 0 ? (
              <tr><td colSpan={7} style={{ padding: '32px', textAlign: 'center', color: '#94A3B8' }}>{loading ? 'Loading signals…' : 'No signals match the selected filter.'}</td></tr>
            ) : displayed.map((s, i) => {
              const isBull = s.prediction.includes('Buy');
              const pct = changePercent(s);
              const targetPct = targetPercent(s);
              const isActive = s.prediction !== 'Hold';
              const isSelected = selected?.symbol === s.symbol;
              return (
                <tr key={s.symbol} onClick={() => onSelect(s)}
                  tabIndex={0} aria-selected={isSelected}
                  onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onSelect(s); } }}
                  style={{
                    borderBottom: '1px solid rgba(59,130,246,0.05)', cursor: 'pointer',
                    background: isSelected ? 'rgba(37,99,235,0.08)' : i % 2 === 0 ? 'transparent' : 'rgba(255,255,255,0.01)',
                    transition: 'background 120ms',
                  }}
                  onMouseEnter={e => { if (!isSelected) (e.currentTarget as HTMLElement).style.background = 'rgba(59,130,246,0.06)'; }}
                  onMouseLeave={e => { (e.currentTarget as HTMLElement).style.background = isSelected ? 'rgba(37,99,235,0.08)' : i % 2 === 0 ? 'transparent' : 'rgba(255,255,255,0.01)'; }}
                >
                  <td style={{ padding: '11px 16px', fontFamily: 'JetBrains Mono,monospace', fontWeight: 700, color: '#F1F5F9', whiteSpace: 'nowrap' }}>
                    {displaySymbol(s.symbol)}
                    <span style={{ marginLeft: 6, fontSize: 10, color: '#334155', background: 'rgba(59,130,246,0.08)', borderRadius: 4, padding: '1px 5px' }}>{marketLabel(s.symbol)}</span>
                  </td>
                  <td style={{ padding: '11px 16px', color: '#64748B', maxWidth: 160, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{s.name}</td>
                  <td style={{ padding: '11px 16px', fontFamily: 'JetBrains Mono,monospace', color: '#F1F5F9', fontWeight: 600 }}>{formatMarketPrice(s.symbol, s.price)}</td>
                  <td style={{ padding: '11px 16px', fontFamily: 'JetBrains Mono,monospace', color: pct === null ? '#64748B' : pct >= 0 ? '#10B981' : '#EF4444', fontWeight: 600 }}>
                    {pct === null ? '—' : `${pct >= 0 ? '▲' : '▼'} ${Math.abs(pct).toFixed(2)}%`}
                  </td>
                  <td style={{ padding: '11px 16px' }}>
                    <span style={{
                      fontSize: 11, fontWeight: 700, padding: '3px 9px', borderRadius: 6,
                      color: predColor(s.prediction),
                      background: `${predColor(s.prediction)}18`,
                      border: `1px solid ${predColor(s.prediction)}33`,
                    }}>{s.prediction}</span>
                  </td>
                  <td style={{ padding: '11px 16px', fontFamily: 'JetBrains Mono,monospace', color: '#94A3B8', fontSize: 11 }}>
                    <div>{formatMarketPrice(s.symbol, s.predicted_price)}</div>
                    <div style={{ color: targetPct === null ? '#475569' : targetPct >= 0 ? '#10B981' : '#EF4444', fontSize: 10, marginTop: 2 }}>
                      {targetPct === null ? '—' : `${targetPct >= 0 ? '+' : ''}${targetPct.toFixed(2)}%`}
                    </div>
                  </td>
                  <td style={{ padding: '11px 16px' }}>
                    <span style={{
                      fontSize: 11, fontWeight: 600, padding: '3px 10px', borderRadius: 20,
                      background: isActive ? (isBull ? 'rgba(16,185,129,0.15)' : 'rgba(239,68,68,0.15)') : 'rgba(71,85,105,0.2)',
                      color: isActive ? (isBull ? '#10B981' : '#EF4444') : '#64748B',
                      border: `1px solid ${isActive ? (isBull ? 'rgba(16,185,129,0.3)' : 'rgba(239,68,68,0.3)') : 'rgba(71,85,105,0.3)'}`,
                    }}>{s.experimental_signal === s.prediction ? 'Experimental' : isActive ? 'Active' : 'Hold'}</span>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
