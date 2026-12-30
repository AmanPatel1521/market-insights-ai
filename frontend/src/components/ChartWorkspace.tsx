import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { Checkbox, Menu, MenuItem, Tooltip } from '@mui/material';
import {
  Add, CandlestickChart, CenterFocusStrong, Fullscreen, FullscreenExit, OpenInNew,
  PhotoCameraOutlined, QueryStats, Remove, ExpandMore,
} from '@mui/icons-material';
import { dispose, type Chart, type KLineData } from 'klinecharts';
import { intervalLabels as labels, intervals, liveBar, type ChartProps, type Interval } from '@/types/chart';
import { formatMarketPrice } from '@/lib/marketSymbols';
import { chartTypes, createChart, saveImage, setChartType, setSignals, setStudies, setWindow, studies, type ChartType } from '@/lib/chartEngine';
import DrawingTools from './DrawingTools';
import OfficialChart, { tradingViewUrl } from './OfficialChart';
import styles from './ChartWorkspace.module.css';

const periods = Object.keys(intervals) as Interval[];
const ranges = [
  { label: '1D', days: 1 }, { label: '5D', days: 5 }, { label: '1M', days: 30 },
  { label: '3M', days: 90 }, { label: '6M', days: 180 }, { label: '1Y', days: 365 }, { label: '5Y', days: 1826 },
];
const scales = { normal: 'Price', percentage: '%', logarithm: 'Log' };

function readSetting(key: string) {
  try { return localStorage.getItem('chart.' + key); } catch { return null; }
}

function writeSetting(key: string, value: string) {
  try { localStorage.setItem('chart.' + key, value); } catch { /* Session only. */ }
}

export default function ChartWorkspace(props: ChartProps) {
  const { quote, height = 420 } = props;
  const { interval, selectInterval, horizon, signal, target } = props.chartData;
  const [widgetSelected, setOfficial] = useState(false);
  const externalOnly = quote.symbol.endsWith('.NS');
  const official = !externalOnly && widgetSelected;
  const [expanded, setExpanded] = useState(false);
  const [type, setType] = useState<ChartType>(() => {
    const stored = readSetting('style') as ChartType;
    return Object.hasOwn(chartTypes, stored) ? stored : 'candle_solid';
  });
  const [indicators, setIndicators] = useState(() => (readSetting('studies') ?? 'VOL').split(',').filter(Boolean));
  const [showMA, setMA] = useState(() => readSetting('sma') !== 'false');
  const selected = useMemo(() => (props.sma ?? showMA) ? ['MA', ...indicators] : indicators, [props.sma, showMA, indicators]);
  const [menu, setMenu] = useState<{ anchor: HTMLElement; kind: 'style' | 'studies' }>();
  const symbol = quote.symbol;
  const panes = studies.filter(study => !study.price && selected.includes(study.name)).length;

  useEffect(() => {
    if (!expanded) return;
    const previous = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const escape = (event: KeyboardEvent) => { if (event.key === 'Escape') setExpanded(false); };
    window.addEventListener('keydown', escape);
    return () => { document.body.style.overflow = previous; window.removeEventListener('keydown', escape); };
  }, [expanded]);

  function toggle(name: string) {
    if (name === 'MA') {
      const value = !selected.includes(name);
      setMA(value);
      props.onSmaChange?.(value);
      writeSetting('sma', String(value));
    } else {
      const next = indicators.includes(name) ? indicators.filter(item => item !== name) : [...indicators, name];
      setIndicators(next);
      writeSetting('studies', next.join(','));
    }
  }

  return (
    <section data-testid="chart-workspace" aria-label="Market chart"
      className={styles.workspace + (expanded ? ' ' + styles.expanded : '')}>
      <div className={styles.header}>
        <div className={styles.group} role="group" aria-label="Chart provider">
          <button type="button" aria-pressed={!official} onClick={() => setOfficial(false)}>In-app</button>
          {externalOnly ? (
            <Tooltip title="NSE charts open on TradingView">
              <a href={tradingViewUrl(symbol, interval)} rel="noopener noreferrer" target="_blank">
                TradingView <OpenInNew />
              </a>
            </Tooltip>
          ) : (
            <button type="button" aria-pressed={official} onClick={() => setOfficial(true)}>TradingView</button>
          )}
        </div>
        {!official && (
          <div className={styles.group}>
            <Tooltip title="Chart style">
              <button type="button" aria-label="Chart style" aria-haspopup="menu"
                onClick={event => setMenu({ kind: 'style', anchor: event.currentTarget })}>
                <CandlestickChart /><span className={styles.caption}>{chartTypes[type]}</span><ExpandMore />
              </button>
            </Tooltip>
            <Tooltip title="Indicators">
              <button type="button" aria-label="Indicators" aria-haspopup="menu"
                onClick={event => setMenu({ kind: 'studies', anchor: event.currentTarget })}>
                <QueryStats /><span className={styles.caption}>Indicators</span>{selected.length || ''}
              </button>
            </Tooltip>
          </div>
        )}
        <div className={styles.actions}>
          {!externalOnly && <Tooltip title="Open on TradingView">
            <a aria-label="Open on TradingView" href={tradingViewUrl(symbol, interval)} rel="noopener noreferrer" target="_blank"><OpenInNew /></a>
          </Tooltip>}
          <Tooltip title={expanded ? 'Exit fullscreen' : 'Fullscreen'}>
            <button type="button" aria-label={expanded ? 'Exit fullscreen' : 'Fullscreen'} onClick={() => setExpanded(!expanded)}>
              {expanded ? <FullscreenExit /> : <Fullscreen />}
            </button>
          </Tooltip>
        </div>
      </div>
      <Menu anchorEl={menu?.anchor ?? null} open={!!menu} onClose={() => setMenu(undefined)}
        slotProps={{ paper: { sx: { background: '#152133', color: '#e1e8f0', maxHeight: 420 } } }}>
        {menu?.kind === 'style' ? (Object.keys(chartTypes) as ChartType[]).map(key => (
          <MenuItem key={key} selected={type === key} onClick={() => {
            setType(key); writeSetting('style', key); setMenu(undefined);
          }}>{chartTypes[key]}</MenuItem>
        )) : studies.map(({ name, label }) => (
          <MenuItem key={name} dense role="menuitemcheckbox" aria-checked={selected.includes(name)} onClick={() => toggle(name)}>
            <Checkbox size="small" tabIndex={-1} checked={selected.includes(name)} sx={{ color: '#8296ad', p: 0.5, mr: 1 }} />
            {label}
          </MenuItem>
        ))}
      </Menu>
      <div className={styles.intervals} role="group" aria-label="Candle interval">
          {periods.map(key => (
            <button type="button" key={key} aria-pressed={key === interval}
              onClick={() => selectInterval(key)}>{labels[key]}</button>
          ))}
          <span className={styles.zone}>{official || ['minute', 'hour'].includes(intervals[interval].type) ? 'IST' : 'Session date'}</span>
      </div>
      {expanded && (
        <div className={styles.status} role="status">
          <span>{symbol} · {horizon}</span><strong>{signal}</strong>
          {target != null && <span>Target {formatMarketPrice(symbol, target)}</span>}
        </div>
      )}
      <div className={styles.body} style={{
        height: official ? Math.max(540, height) : height + panes * 96,
        minHeight: expanded && !official ? 350 + panes * 96 : undefined,
      }}>
        {official ? <OfficialChart symbol={symbol} interval={interval} /> :
          <LocalChart key={symbol + interval} {...props} interval={interval} type={type} selected={selected} />}
      </div>
    </section>
  );
}

interface LocalProps extends ChartProps { interval: Interval; type: ChartType; selected: string[] }

function LocalChart(props: LocalProps) {
  const { bars, failed, retry } = props.chartData;
  if (!bars.length) {
    return <div className={styles.message} role="status">{failed ? <>
      History unavailable for {labels[props.interval]}. <button type="button" onClick={retry}>Retry</button>
    </> : 'Loading candles...'}</div>;
  }
  return (
    <>
      {failed && <div className={styles.warning} role="status">Price history refresh delayed</div>}
      <Plot {...props} bars={bars} />
    </>
  );
}

function Plot({ quote, interval, bars, type, selected, chartData, showMarkers = true }: LocalProps & { bars: KLineData[] }) {
  const root = useRef<HTMLDivElement>(null);
  const [chart, setChart] = useState<Chart>();
  const update = useRef<(value: KLineData) => void>(undefined);
  const [scale, setScale] = useState<keyof typeof scales>('normal');
  const { symbol } = quote;
  const { signal, origin, target } = chartData;
  const precision = bars[0].close < 1 ? 4 : 2;

  useLayoutEffect(() => {
    const instance = createChart(root.current!, symbol, interval, precision);
    const observer = new ResizeObserver(() => instance.resize());
    observer.observe(root.current!);
    setChart(instance);
    return () => { observer.disconnect(); dispose(instance); };
  }, [symbol, interval, precision]);

  useLayoutEffect(() => {
    if (!chart) return;
    const existing = chart.getDataList();
    const { to } = chart.getVisibleRange();
    const anchor = to < existing.length ? existing[to - 1]?.timestamp : null;
    chart.setDataLoader({
      getBars: ({ callback }) => callback([...bars], false),
      subscribeBar: ({ callback }) => { update.current = callback; },
    });
    if (anchor) chart.scrollToTimestamp(anchor);
    else chart.scrollToRealTime();
  }, [chart, bars]);

  useEffect(() => {
    const last = chart?.getDataList().at(-1);
    if (!last) return;
    const next = liveBar(last, quote, interval);
    if (next) update.current?.(next);
  }, [chart, bars, interval, quote]);

  useEffect(() => { if (chart) setChartType(chart, type); }, [chart, type]);
  useEffect(() => { if (chart) setStudies(chart, selected); }, [chart, selected]);
  useEffect(() => {
    if (chart) setSignals(chart, bars, showMarkers && target != null ? signal : undefined, origin);
  }, [chart, bars, signal, target, origin, showMarkers]);
  useEffect(() => {
    if (!chart) return;
    const element = root.current!;
    const resize = () => chart.overrideYAxis({
      paneId: 'candle_pane', name: scale, gap: { top: element.clientWidth < 540 ? 0.52 : 0.35, bottom: 0.14 },
    });
    const observer = new ResizeObserver(resize);
    observer.observe(element);
    resize();
    return () => observer.disconnect();
  }, [chart, scale]);

  const duration = (bars[bars.length - 1].timestamp - bars[0].timestamp) / 86400000;
  const minimum = { minute: 1, hour: 1, day: 30, week: 90, month: 365 }[intervals[interval].type];
  return (
    <>
      <div className={styles.plot}>
        {chart && <DrawingTools chart={chart} storageKey={'chart.drawings.' + symbol + '.' + interval} />}
        <div ref={root} className={styles.canvas} data-testid="chart-canvas" />
      </div>
      {chart && (
        <div className={styles.footer}>
          <div className={styles.group} role="group" aria-label="Visible range">
            {ranges.filter(r => r.days >= minimum && r.days < duration).map(({ days, label }) => (
              <button key={label} type="button" onClick={() => setWindow(chart, days)}>{label}</button>
            ))}
            <button type="button" onClick={() => setWindow(chart, 0)}>All</button>
          </div>
          <div className={styles.actions}>
            <select aria-label="Price scale" value={scale} onChange={e => setScale(e.target.value as keyof typeof scales)}>
              {Object.entries(scales).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
            </select>
            <Tooltip title="Zoom out"><button type="button" aria-label="Zoom out" onClick={() => chart.zoomAtCoordinate(0.8)}><Remove /></button></Tooltip>
            <Tooltip title="Zoom in"><button type="button" aria-label="Zoom in" onClick={() => chart.zoomAtCoordinate(1.25)}><Add /></button></Tooltip>
            <Tooltip title="Reset view"><button type="button" aria-label="Reset view" onClick={() => { setScale('normal'); setWindow(chart); }}><CenterFocusStrong /></button></Tooltip>
            <Tooltip title="Download PNG"><button type="button" aria-label="Download PNG" onClick={() => saveImage(chart, symbol, interval)}><PhotoCameraOutlined /></button></Tooltip>
          </div>
        </div>
      )}
    </>
  );
}
