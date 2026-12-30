import { useCallback, useEffect, useRef, useState } from 'react';
import { Tooltip } from '@mui/material';
import {
  NearMeOutlined, ShowChart, HorizontalRule, MoreVert, NorthEast, DragHandle, FormatAlignLeft,
  BrushOutlined, Undo, DeleteOutline,
} from '@mui/icons-material';
import type { Chart, OverlayCreate } from 'klinecharts';
import styles from './ChartWorkspace.module.css';

const tools = [
  { name: 'segment', label: 'Trend line', Icon: ShowChart },
  { name: 'horizontalStraightLine', label: 'Horizontal level', Icon: HorizontalRule },
  { name: 'verticalStraightLine', label: 'Vertical line', Icon: MoreVert },
  { name: 'rayLine', label: 'Ray', Icon: NorthEast },
  { name: 'priceChannelLine', label: 'Price channel', Icon: DragHandle },
  { name: 'fibonacciLine', label: 'Fibonacci retracement', Icon: FormatAlignLeft },
  { name: 'brush', label: 'Brush', Icon: BrushOutlined },
];
interface Drawing { name: string; points: Array<{ timestamp: number; value: number }> }

const groupId = 'drawings';

export default function DrawingTools({ chart, storageKey }: { chart: Chart; storageKey: string }) {
  const pending = useRef<string | null>(null);
  const [active, setActive] = useState('');
  const [count, setCount] = useState(0);
  const [saveFailed, setSaveFailed] = useState(false);

  const save = useCallback(() => {
    // Removal events fire just before the overlay is detached.
    queueMicrotask(() => {
      const drawings = chart.getOverlays({ groupId }).filter(item => item.currentStep === -1)
        .map(({ name, points }) => ({ name, points: points.map(({ timestamp, value }) => ({ timestamp, value })) }));
      setCount(drawings.length);
      try {
        localStorage.setItem(storageKey, JSON.stringify(drawings));
        setSaveFailed(false);
      } catch { setSaveFailed(true); }
    });
  }, [chart, storageKey]);

  const overlay = useCallback((name: string, points?: Drawing['points']): OverlayCreate => ({
    name, groupId, points, paneId: 'candle_pane',
    styles: { line: { color: '#64adff', size: 2 } },
    onDrawEnd: () => { pending.current = null; setActive(''); save(); },
    onPressedMoveEnd: save, onRemoved: save,
  }), [save]);

  const cancel = useCallback(() => {
    if (pending.current) chart.removeOverlay({ id: pending.current });
    pending.current = null;
    setActive('');
  }, [chart]);

  useEffect(() => {
    if (chart.getOverlays({ groupId }).length) return;
    try {
      const saved: Drawing[] = JSON.parse(localStorage.getItem(storageKey) || '[]');
      const valid = saved.filter(item => tools.some(tool => tool.name === item.name)
        && item.points.length && item.points.every(p => Number.isFinite(p.timestamp) && Number.isFinite(p.value)));
      if (valid.length) chart.createOverlay(valid.map(({ name, points }) => overlay(name, points)));
      setCount(valid.length);
    } catch { setSaveFailed(true); }
  }, [chart, storageKey, overlay]);

  useEffect(() => {
    if (!active) return;
    const escape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') { event.stopPropagation(); cancel(); }
    };
    window.addEventListener('keydown', escape, true);
    return () => window.removeEventListener('keydown', escape, true);
  }, [active, cancel]);

  function draw(name: string) {
    cancel();
    if (name === active) return;
    const id = chart.createOverlay(overlay(name));
    if (typeof id === 'string') { pending.current = id; setActive(name); }
  }

  function undo() {
    if (pending.current) return cancel();
    const last = chart.getOverlays({ groupId }).at(-1);
    if (last) chart.removeOverlay({ id: last.id });
  }

  return (
    <div className={styles.drawings} role="toolbar" aria-label="Drawing tools">
      <Tooltip title="Cursor"><button type="button" aria-label="Cursor" aria-pressed={!active} onClick={cancel}><NearMeOutlined /></button></Tooltip>
      {tools.map(({ name, label, Icon }) => (
        <Tooltip key={name} title={label}>
          <button type="button" aria-label={label} aria-pressed={active === name} onClick={() => draw(name)}><Icon /></button>
        </Tooltip>
      ))}
      <Tooltip title="Undo drawing"><span><button type="button" aria-label="Undo drawing" disabled={!count && !active} onClick={undo}><Undo /></button></span></Tooltip>
      <Tooltip title="Clear drawings"><span><button type="button" aria-label="Clear drawings" disabled={!count && !active} onClick={() => {
        cancel(); chart.removeOverlay({ groupId });
      }}><DeleteOutline /></button></span></Tooltip>
      {saveFailed && <span role="alert" className={styles.warning}>Drawings not saved</span>}
    </div>
  );
}
