'use client';
import { useState } from 'react';
import { useStockWS } from '@/contexts/StockWSContext';
import type { Stock } from '../DashboardClient';

interface TopBarProps {
  stocks: Stock[];
  activeNav: string;
  onNavChange: (id: string) => void;
  onSelect: (s: Stock) => void;
}

const NAV = [
  { id: 'dashboard', label: 'Dashboard' },
  { id: 'markets', label: 'Markets' },
  { id: 'signals', label: 'Signals' },
  { id: 'analytics', label: 'Analytics' },
  { id: 'portfolio', label: 'Portfolio' },
  { id: 'help', label: 'Help' },
];

function formatCurrency(value: unknown, digits = 0) {
  return typeof value === 'number' && Number.isFinite(value) ? `₹${value.toFixed(digits)}` : '—';
}

export default function TopBar({ stocks, activeNav, onNavChange, onSelect }: TopBarProps) {
  const { connected } = useStockWS();
  const [search, setSearch] = useState('');
  const [showResults, setShowResults] = useState(false);

  const results = search.length > 1
    ? stocks.filter(s => s.symbol.toLowerCase().includes(search.toLowerCase()) || s.name.toLowerCase().includes(search.toLowerCase())).slice(0, 6)
    : [];

  return (
    <div style={{
      background: 'rgba(8,12,20,0.95)', borderBottom: '1px solid rgba(59,130,246,0.1)',
      backdropFilter: 'blur(20px)', display: 'flex', alignItems: 'center',
      padding: '0 20px', height: 54, gap: 24, flexShrink: 0, position: 'relative', zIndex: 50,
    }}>
      {/* Brand */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexShrink: 0 }}>
        <span style={{ width: 8, height: 8, borderRadius: '50%', background: '#3B82F6', display: 'inline-block' }} />
        <span style={{ fontWeight: 800, color: '#F1F5F9', fontSize: 14, letterSpacing: '-0.02em' }}>MARKET INSIGHTS</span>
      </div>

      {/* Nav tabs */}
      <nav className="dashboard-top-nav" style={{ display: 'flex', gap: 2, alignItems: 'center' }}>
        {NAV.map(item => (
          <button key={item.id} onClick={() => onNavChange(item.id)}
            style={{
              background: 'none', border: 'none', cursor: 'pointer', padding: '4px 12px',
              fontSize: 13, fontWeight: activeNav === item.id ? 600 : 400,
              color: activeNav === item.id ? '#F1F5F9' : '#64748B',
              borderBottom: activeNav === item.id ? '2px solid #3B82F6' : '2px solid transparent',
              transition: 'all 150ms',
            }}>{item.label}</button>
        ))}
      </nav>

      {/* Search */}
      <div style={{ flex: 1, maxWidth: 280, position: 'relative' }}>
        <input
          value={search}
          onChange={e => { setSearch(e.target.value); setShowResults(true); }}
          onBlur={() => setTimeout(() => setShowResults(false), 200)}
          placeholder="Search stocks…"
          style={{
            width: '100%', background: 'rgba(255,255,255,0.05)', border: '1px solid rgba(59,130,246,0.15)',
            borderRadius: 8, padding: '6px 12px 6px 32px', color: '#94A3B8', fontSize: 13, outline: 'none',
          }}
        />
        <span style={{ position: 'absolute', left: 10, top: '50%', transform: 'translateY(-50%)', color: '#475569', fontSize: 14 }}>🔍</span>
        {showResults && results.length > 0 && (
          <div style={{
            position: 'absolute', top: '110%', left: 0, right: 0, background: '#0D1526',
            border: '1px solid rgba(59,130,246,0.2)', borderRadius: 10, overflow: 'hidden', zIndex: 100,
          }}>
            {results.map(s => {
              const isBull = s.prediction.includes('Buy');
              return (
                <button key={s.symbol} onClick={() => { onSelect(s); setSearch(''); setShowResults(false); }}
                  style={{ width: '100%', padding: '10px 14px', background: 'none', border: 'none', cursor: 'pointer', display: 'flex', justifyContent: 'space-between', alignItems: 'center', borderBottom: '1px solid rgba(59,130,246,0.06)' }}>
                  <div style={{ textAlign: 'left' }}>
                    <div style={{ color: '#F1F5F9', fontSize: 12, fontWeight: 600 }}>{s.symbol.replace(/\.(NS|BO)$/, '')}</div>
                    <div style={{ color: '#475569', fontSize: 11 }}>{s.name.slice(0, 28)}</div>
                  </div>
                  <div style={{ color: isBull ? '#10B981' : '#EF4444', fontSize: 11, fontFamily: 'monospace' }}>
                    {formatCurrency(s.price)}
                  </div>
                </button>
              );
            })}
          </div>
        )}
      </div>

      {/* Live pill + user */}
      <div style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: 12 }}>
        <div style={{
          display: 'flex', alignItems: 'center', gap: 6, padding: '4px 12px', borderRadius: 20,
          background: connected ? 'rgba(16,185,129,0.1)' : 'rgba(239,68,68,0.1)',
          border: `1px solid ${connected ? 'rgba(16,185,129,0.25)' : 'rgba(239,68,68,0.25)'}`,
        }}>
          <span className={connected ? 'ws-dot ws-dot--live' : 'ws-dot'}
            style={{ width: 6, height: 6, borderRadius: '50%', background: connected ? '#10B981' : '#EF4444', display: 'inline-block' }} />
          <span style={{ fontSize: 11, fontWeight: 600, color: connected ? '#10B981' : '#EF4444' }}>{connected ? 'LIVE' : 'OFFLINE'}</span>
        </div>
        <div style={{ width: 30, height: 30, borderRadius: '50%', background: 'linear-gradient(135deg,#2563EB,#0EA5E9)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 13, fontWeight: 700, color: 'white' }}>A</div>
      </div>
    </div>
  );
}
