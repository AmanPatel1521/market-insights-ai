'use client';
import { useState, useCallback, useEffect, useMemo, useRef } from 'react';
import type { Stock } from '../DashboardClient';
import { CHART_HEADERS, CHART_PRIVACY, MAX_FILE_SIZE_MB } from '@/lib/api';
import { displaySymbol, formatMarketPrice } from '@/lib/marketSymbols';

import { chartSource, providerNotice, type ChartForecast } from '@/lib/chartForecast';

type MetricMode = 'bullish' | 'bearish' | 'all';
type MoverMode = 'all' | 'gainers' | 'losers';

interface RightPanelProps {
  stocks: Stock[];
  apiUrl: string;
  selected: Stock | null;
  onSelectStock: (stock: Stock) => void;
}

function Section({ title, action, children }: { title: string; action?: React.ReactNode; children: React.ReactNode }) {
  return (
    <div style={{ background: '#0D1526', border: '1px solid rgba(59,130,246,0.12)', borderRadius: 12, overflow: 'hidden' }}>
      <div style={{ padding: '12px 16px', borderBottom: '1px solid rgba(59,130,246,0.08)', display: 'flex', justifyContent: 'space-between', gap: 10, alignItems: 'center' }}>
        <span style={{ fontSize: 11, fontWeight: 700, color: '#94A3B8', letterSpacing: '0.08em', textTransform: 'uppercase' }}>{title}</span>
        {action}
      </div>
      <div style={{ padding: 14 }}>{children}</div>
    </div>
  );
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

function safeNumber(value: unknown) {
  return typeof value === 'number' && Number.isFinite(value) ? value : null;
}

function predColor(prediction: string) {
  if (prediction.includes('Buy')) return '#10B981';
  if (prediction.includes('Sell')) return '#EF4444';
  return '#F59E0B';
}

const controlStyle = {
  background: 'rgba(255,255,255,0.05)',
  border: '1px solid rgba(59,130,246,0.18)',
  borderRadius: 8,
  color: '#CBD5E1',
  fontSize: 11,
  fontWeight: 700,
  height: 28,
  outline: 'none',
  padding: '0 8px',
};

export default function RightPanel({ stocks, apiUrl, selected, onSelectStock }: RightPanelProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const request = useRef<AbortController | null>(null);
  useEffect(() => () => request.current?.abort(), []);
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [pred, setPred] = useState<ChartForecast | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [metricMode, setMetricMode] = useState<MetricMode | null>('bullish');
  const [moverMode, setMoverMode] = useState<MoverMode>('all');

  useEffect(() => {
    if (!file) {
      setPreview(null);
      return;
    }
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  const analyze = useCallback(async (f: File) => {
    request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    setLoading(true);
    setError(null);
    setPred(null);

    const fd = new FormData();
    fd.append('file', f);

    try {
      const res = await fetch(`${apiUrl}/api/predict_from_image`, {
        method: 'POST', headers: CHART_HEADERS, body: fd, signal: controller.signal,
      });
      const body = await res.text();

      if (!res.ok) {
        let message = `Image prediction failed (${res.status})`;
        try {
          const parsed = JSON.parse(body);
          message = parsed.detail || message;
        } catch {
          if (res.status === 413) message = `Please keep chart images under ${MAX_FILE_SIZE_MB}MB.`;
        }
        throw new Error(message);
      }

      const data = JSON.parse(body) as ChartForecast;
      if (!data.prediction) throw new Error('The image service returned an empty prediction.');
      if (!controller.signal.aborted) setPred(data);
    } catch (e) {
      if (!controller.signal.aborted) setError(e instanceof Error ? e.message : 'Unable to analyze this chart image.');
    } finally {
      if (!controller.signal.aborted) setLoading(false);
    }
  }, [apiUrl]);

  const handleFile = useCallback((f: File) => {
    request.current?.abort();
    setLoading(false);
    setPred(null);
    setFile(null);
    if (!['image/jpeg', 'image/png', 'image/webp'].includes(f.type)) {
      setError('Use a PNG, JPEG or WebP chart.');
      return;
    }
    if (f.size > MAX_FILE_SIZE_MB * 1024 * 1024) {
      setError(`Please keep chart images under ${MAX_FILE_SIZE_MB}MB.`);
      return;
    }
    setError(null);
    setFile(f);
  }, []);

  const clearFile = useCallback(() => {
    request.current?.abort();
    setLoading(false);
    setFile(null);
    setPred(null);
    setError(null);
    if (inputRef.current) inputRef.current.value = '';
  }, []);

  const bullishStocks = useMemo(() => (
    [...stocks]
      .filter(s => s.prediction.includes('Buy'))
      .sort((a, b) => (targetPercent(b) ?? 0) - (targetPercent(a) ?? 0))
  ), [stocks]);

  const bearishStocks = useMemo(() => (
    [...stocks]
      .filter(s => s.prediction.includes('Sell'))
      .sort((a, b) => (changePercent(a) ?? 0) - (changePercent(b) ?? 0))
  ), [stocks]);

  const activeStocks = useMemo(() => (
    [...stocks].sort((a, b) => Math.abs(changePercent(b) ?? 0) - Math.abs(changePercent(a) ?? 0))
  ), [stocks]);

  const metricStocks = useMemo(() => {
    if (metricMode === 'bullish') return bullishStocks;
    if (metricMode === 'bearish') return bearishStocks;
    if (metricMode === 'all') return activeStocks;
    return [];
  }, [activeStocks, bearishStocks, bullishStocks, metricMode]);

  const gainers = useMemo(() => (
    stocks.filter(s => (changePercent(s) ?? 0) > 0).sort((a, b) => (changePercent(b) ?? 0) - (changePercent(a) ?? 0))
  ), [stocks]);

  const losers = useMemo(() => (
    stocks.filter(s => (changePercent(s) ?? 0) < 0).sort((a, b) => (changePercent(a) ?? 0) - (changePercent(b) ?? 0))
  ), [stocks]);

  const movers = useMemo(() => {
    if (moverMode === 'gainers') return gainers.slice(0, 8);
    if (moverMode === 'losers') return losers.slice(0, 8);

    const unique = new Map<string, Stock>();
    [...gainers.slice(0, 4), ...losers.slice(0, 4)].forEach(stock => unique.set(stock.symbol, stock));
    return Array.from(unique.values());
  }, [gainers, losers, moverMode]);

  const bullCount = bullishStocks.length;
  const bearCount = bearishStocks.length;
  const bullPct = stocks.length ? ((bullCount / stocks.length) * 100).toFixed(0) : '0';
  const bearPct = stocks.length ? ((bearCount / stocks.length) * 100).toFixed(0) : '0';

  const metricCards: { id: MetricMode; label: string; value: string; sub: string; color: string; list: Stock[] }[] = [
    { id: 'bullish', label: 'Bullish Signals', value: `${bullCount}`, sub: `${bullPct}% of tracked`, color: '#10B981', list: bullishStocks },
    { id: 'bearish', label: 'Bearish Signals', value: `${bearCount}`, sub: `${bearPct}% of tracked`, color: '#EF4444', list: bearishStocks },
    { id: 'all', label: 'Total Tracked', value: `${stocks.length}`, sub: 'NSE, crypto & gold', color: '#3B82F6', list: activeStocks },
  ];

  const pickMetric = useCallback((mode: MetricMode, list: Stock[]) => {
    setMetricMode(mode);
    if (list[0]) onSelectStock(list[0]);
  }, [onSelectStock]);

  const isLong = pred?.prediction === 'Long';
  const isHold = pred?.prediction === 'Hold';
  const notice = providerNotice(pred?.gemini_status);
  const predictionSymbol = pred?.symbol || selected?.symbol || '';
  const pnl = pred?.entry_price && pred?.exit_price
    ? ((pred.exit_price - pred.entry_price) / pred.entry_price * 100).toFixed(2)
    : null;

  return (
    <div className="dashboard-right-panel" style={{
      width: 300, borderLeft: '1px solid rgba(59,130,246,0.08)', overflowY: 'auto',
      display: 'flex', flexDirection: 'column', gap: 12, padding: '16px 12px', background: '#080C14',
    }}>
      <Section title="Chart Image Upload">
        <p style={{ color: '#94A3B8', fontSize: 12, lineHeight: 1.5, margin: '0 0 10px' }}>
          {CHART_PRIVACY}
        </p>
        <div
          role="button"
          tabIndex={0}
          aria-label="Upload chart image"
          onKeyDown={e => { if ((e.key === 'Enter' || e.key === ' ') && !loading) { e.preventDefault(); inputRef.current?.click(); } }}
          onPaste={e => { const f = e.clipboardData.files[0]; if (f) handleFile(f); }}
          onDragOver={e => { e.preventDefault(); setIsDragging(true); }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={e => {
            e.preventDefault();
            setIsDragging(false);
            const droppedFile = e.dataTransfer.files[0];
            if (droppedFile) handleFile(droppedFile);
          }}
          onClick={() => { if (!loading) inputRef.current?.click(); }}
          style={{
            border: `2px dashed ${isDragging ? '#3B82F6' : 'rgba(59,130,246,0.2)'}`,
            borderRadius: 10, padding: preview ? 0 : '24px 16px', cursor: loading ? 'wait' : 'pointer',
            background: isDragging ? 'rgba(37,99,235,0.08)' : 'rgba(255,255,255,0.02)',
            transition: 'all 200ms', textAlign: 'center', overflow: 'hidden', marginBottom: 10,
          }}
        >
          <input
            ref={inputRef}
            type="file"
            accept="image/jpeg,image/png,image/webp"
            onClick={e => e.stopPropagation()}
            style={{ display: 'none' }}
            onChange={e => {
              const nextFile = e.target.files?.[0];
              if (nextFile) handleFile(nextFile);
              e.currentTarget.value = '';
            }}
          />
          {preview ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={preview} alt="Uploaded chart preview" style={{ width: '100%', borderRadius: 8, display: 'block', maxHeight: 120, objectFit: 'contain' }} />
          ) : (
            <>
              <div style={{ color: '#94A3B8', fontSize: 13, fontWeight: 700, marginBottom: 4 }}>Upload chart image</div>
              <div style={{ color: '#475569', fontSize: 12 }}>Drop image or click to browse</div>
            </>
          )}
        </div>

        {file && (
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8, marginBottom: 8 }}>
            <span style={{ color: '#64748B', fontSize: 11, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{file.name}</span>
            <button
              type="button"
              onClick={clearFile}
              style={{ background: 'rgba(71,85,105,0.2)', border: '1px solid rgba(71,85,105,0.35)', borderRadius: 6, color: '#CBD5E1', cursor: 'pointer', fontSize: 11, padding: '3px 8px' }}
            >
              Clear
            </button>
          </div>
        )}

        <button
          type="button"
          onClick={() => file && analyze(file)}
          disabled={!file || loading}
          style={{
            width: '100%', padding: '10px', borderRadius: 8, border: 'none', cursor: file && !loading ? 'pointer' : 'default',
            background: file ? 'linear-gradient(135deg,#2563EB,#0EA5E9)' : 'rgba(71,85,105,0.3)',
            color: file ? 'white' : '#475569', fontWeight: 700, fontSize: 13, marginBottom: loading ? 8 : 0,
            transition: 'all 200ms',
          }}
        >
          {loading ? 'Analyzing...' : pred ? 'Analyze Again' : 'Analyze Chart'}
        </button>

        {loading && (
          <div style={{ background: 'rgba(37,99,235,0.08)', border: '1px solid rgba(37,99,235,0.2)', borderRadius: 8, padding: '8px 12px', fontSize: 12, color: '#93C5FD' }}>
            Reading the uploaded chart...
          </div>
        )}

        {error && <div role="alert" style={{ color: '#F87171', fontSize: 12, marginTop: 8, lineHeight: 1.4 }}>{error}</div>}

        {pred && (
          <div style={{ marginTop: 10, display: 'flex', flexDirection: 'column', gap: 6 }}>
            <div style={{
              padding: '10px 14px', borderRadius: 8, fontWeight: 700, fontSize: 14, textAlign: 'center',
              background: isHold ? '#F59E0B18' : isLong ? 'rgba(16,185,129,0.15)' : 'rgba(239,68,68,0.15)',
              color: isHold ? '#FBBF24' : isLong ? '#10B981' : '#EF4444',
              border: `1px solid ${isLong ? 'rgba(16,185,129,0.3)' : 'rgba(239,68,68,0.3)'}`,
            }}>
              {pred.prediction.toUpperCase()} Signal
              {pred.symbol && <span style={{ marginLeft: 8, fontSize: 12, opacity: 0.8 }}>· {pred.symbol}</span>}
            </div>
            <span style={{color:'#CBD5E1', fontSize:12}}>{chartSource[pred.source]}</span>
            {pred.rationale && <span style={{color:'#CBD5E1', fontSize:12, overflowWrap:'anywhere'}}>{pred.rationale}</span>}
            {notice && <span style={{color:'#FBBF24', fontSize:12}}>{notice}</span>}
            {pred.entry_price && (
              <div style={{ display: 'flex', justifyContent: 'space-between', background: 'rgba(16,185,129,0.08)', border: '1px solid rgba(16,185,129,0.15)', borderRadius: 8, padding: '8px 12px' }}>
                <span style={{ color: '#94A3B8', fontSize: 12 }}>{pred.source === 'vision' ? 'Chart close' : 'Market price'}</span>
                <span style={{ fontFamily: 'monospace', color: '#10B981', fontWeight: 700 }}>{formatMarketPrice(predictionSymbol, pred.entry_price)}</span>
              </div>
            )}
            {pred.exit_price && (
              <div style={{ display: 'flex', justifyContent: 'space-between', background: 'rgba(239,68,68,0.08)', border: '1px solid rgba(239,68,68,0.15)', borderRadius: 8, padding: '8px 12px' }}>
                <span style={{ color: '#64748B', fontSize: 12 }}>Target</span>
                <span style={{ fontFamily: 'monospace', color: '#F87171', fontWeight: 700 }}>{formatMarketPrice(predictionSymbol, pred.exit_price)}</span>
              </div>
            )}
            {pnl && (
              <div style={{ textAlign: 'center', fontSize: 12, color: parseFloat(pnl) >= 0 ? '#10B981' : '#EF4444', fontWeight: 700 }}>
                Target change {parseFloat(pnl) >= 0 ? '+' : ''}{pnl}%
              </div>
            )}
          </div>
        )}
      </Section>

      <Section title="Daily Market Metrics">
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          {metricCards.map(metric => {
            const isActive = metricMode === metric.id;
            return (
              <button
                key={metric.id}
                type="button"
                data-testid={`metric-${metric.id}`}
                onClick={() => pickMetric(metric.id, metric.list)}
                style={{
                  display: 'flex', justifyContent: 'space-between', alignItems: 'center', width: '100%',
                  padding: '10px 0', border: 'none', borderBottom: '1px solid rgba(59,130,246,0.06)',
                  background: isActive ? 'rgba(59,130,246,0.07)' : 'transparent', cursor: 'pointer', textAlign: 'left',
                }}
              >
                <div>
                  <div style={{ color: '#64748B', fontSize: 11, marginBottom: 2 }}>{metric.label}</div>
                  <div style={{ fontFamily: 'JetBrains Mono,monospace', fontWeight: 700, fontSize: 18, color: '#F1F5F9' }}>{metric.value}</div>
                </div>
                <span style={{ fontSize: 11, color: metric.color, background: `${metric.color}15`, padding: '2px 8px', borderRadius: 6, fontWeight: 600 }}>{metric.sub}</span>
              </button>
            );
          })}

          {metricMode && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 6, maxHeight: 270, overflowY: 'auto', paddingRight: 2 }}>
              {metricStocks.map(stock => {
                const isSelected = selected?.symbol === stock.symbol;
                return (
                  <button
                    key={stock.symbol}
                    type="button"
                    data-testid={`metric-stock-${stock.symbol}`}
                    onClick={() => onSelectStock(stock)}
                    style={{
                      width: '100%', display: 'grid', gridTemplateColumns: '1fr auto', gap: 8, alignItems: 'center',
                      background: isSelected ? 'rgba(37,99,235,0.12)' : 'rgba(255,255,255,0.02)',
                      border: `1px solid ${isSelected ? 'rgba(59,130,246,0.35)' : 'rgba(59,130,246,0.06)'}`,
                      borderRadius: 8, cursor: 'pointer', padding: '8px 10px', textAlign: 'left',
                    }}
                  >
                    <div style={{ minWidth: 0 }}>
                      <div style={{ color: '#F1F5F9', fontSize: 12, fontWeight: 700, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{displaySymbol(stock.symbol)}</div>
                      <div style={{ color: '#475569', fontSize: 11, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{stock.name}</div>
                    </div>
                    <div style={{ textAlign: 'right' }}>
                      <div style={{ color: predColor(stock.prediction), fontSize: 11, fontWeight: 700 }}>{stock.prediction}</div>
                      <div style={{ color: '#94A3B8', fontSize: 11, fontFamily: 'JetBrains Mono,monospace' }}>{formatMarketPrice(stock.symbol, stock.price)}</div>
                    </div>
                  </button>
                );
              })}
              {metricStocks.length === 0 && (
                <div style={{ color: '#334155', fontSize: 12, textAlign: 'center', padding: '10px 0' }}>No stocks found.</div>
              )}
            </div>
          )}

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
            {[{ label: 'Bull %', val: `${bullPct}%` }, { label: 'Bear %', val: `${bearPct}%` }].map(metric => (
              <div key={metric.label} style={{ background: 'rgba(59,130,246,0.05)', borderRadius: 8, padding: '10px', border: '1px solid rgba(59,130,246,0.1)' }}>
                <div style={{ color: '#475569', fontSize: 11 }}>{metric.label}</div>
                <div style={{ fontFamily: 'JetBrains Mono,monospace', fontWeight: 700, fontSize: 16, color: '#F1F5F9' }}>{metric.val}</div>
              </div>
            ))}
          </div>
        </div>
      </Section>

      <Section
        title="Daily Market Movers"
        action={(
          <select
            aria-label="Market movers category"
            data-testid="market-movers-select"
            value={moverMode}
            onChange={e => setMoverMode(e.target.value as MoverMode)}
            style={controlStyle}
          >
            <option value="all">All movers</option>
            <option value="gainers">Top gainers</option>
            <option value="losers">Top losers</option>
          </select>
        )}
      >
        <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
          {movers.length === 0 ? (
            <div style={{ color: '#94A3B8', fontSize: 12, textAlign: 'center', padding: '16px 0' }}>{stocks.length ? 'No matching movers' : 'Loading...'}</div>
          ) : movers.map(stock => {
            const pct = changePercent(stock) ?? 0;
            const isUp = pct >= 0;
            const isSelected = selected?.symbol === stock.symbol;
            return (
              <button
                key={stock.symbol}
                type="button"
                data-testid={`market-mover-${stock.symbol}`}
                onClick={() => onSelectStock(stock)}
                style={{
                  display: 'flex', alignItems: 'center', gap: 10, padding: '8px 10px', borderRadius: 8,
                  background: isSelected ? 'rgba(37,99,235,0.12)' : 'rgba(255,255,255,0.02)',
                  border: `1px solid ${isSelected ? 'rgba(59,130,246,0.35)' : 'rgba(59,130,246,0.06)'}`,
                  cursor: 'pointer', transition: 'all 150ms', width: '100%', textAlign: 'left',
                }}
              >
                <div style={{
                  width: 32, height: 32, borderRadius: 8, flexShrink: 0,
                  background: isUp ? 'rgba(16,185,129,0.15)' : 'rgba(239,68,68,0.15)',
                  display: 'flex', alignItems: 'center', justifyContent: 'center',
                  fontSize: 12, fontWeight: 800, color: isUp ? '#10B981' : '#EF4444',
                }}>
                  {displaySymbol(stock.symbol).slice(0, 2)}
                </div>
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div style={{ color: '#F1F5F9', fontSize: 12, fontWeight: 600, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                    {displaySymbol(stock.symbol)}
                  </div>
                  <div style={{ color: '#475569', fontSize: 11, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{stock.name.slice(0, 20)}</div>
                </div>
                <div style={{ textAlign: 'right', flexShrink: 0 }}>
                  <div style={{ fontFamily: 'JetBrains Mono,monospace', fontWeight: 700, fontSize: 12, color: isUp ? '#10B981' : '#EF4444' }}>
                    {isUp ? '+' : ''}{pct.toFixed(2)}%
                  </div>
                  <div style={{ color: predColor(stock.prediction), fontSize: 10, fontWeight: 700 }}>{stock.prediction}</div>
                </div>
              </button>
            );
          })}
        </div>
      </Section>
    </div>
  );
}
