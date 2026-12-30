import {
  init, registerIndicator, registerOverlay, type Chart, type KLineData, type OverlayCreate,
} from 'klinecharts';
import { displaySymbol } from './marketSymbols';
import { intervals, type Interval } from '@/types/chart';

export const chartTypes = {
  candle_solid: 'Candles', candle_up_stroke: 'Hollow candles', ohlc: 'OHLC bars', line: 'Line', area: 'Area',
};
export type ChartType = keyof typeof chartTypes;

export const studies = [
  { name: 'MA', label: 'Simple MA (20, 50, 200)', price: true, calcParams: [20, 50, 200] },
  { name: 'EMA', label: 'Exponential MA (12, 26)', price: true, calcParams: [12, 26] },
  { name: 'BOLL', label: 'Bollinger bands', price: true, calcParams: [20, 2] },
  { name: 'ICHIMOKU', label: 'Ichimoku', price: true },
  { name: 'SAR', label: 'Parabolic SAR', price: true },
  { name: 'VOL', label: 'Volume', calcParams: [] },
  { name: 'RSI', label: 'Relative strength (14)', calcParams: [14] },
  { name: 'MACD', label: 'MACD' },
  { name: 'STOCH', label: 'Stochastic' },
  { name: 'ADX', label: 'Average directional index' },
  { name: 'CCI', label: 'Commodity channel index' },
  { name: 'OBV', label: 'On-balance volume' },
];

// These studies are already calculated on the server with extra warm-up history.
for (const [name, fields] of Object.entries({
  STOCH: { stoch_k: 'K', stoch_d: 'D' }, ADX: { adx: 'ADX' },
  ICHIMOKU: { ichimoku_a: 'A', ichimoku_b: 'B', ichimoku_base_line: 'Base', ichimoku_conversion_line: 'Conversion' },
})) {
  registerIndicator({
    name, series: name === 'ICHIMOKU' ? 'price' : 'normal',
    figures: Object.entries(fields).map(([key, title]) => ({ key, title: title + ': ', type: 'line' })),
    calc: data => data,
  });
}

export function setStudies(chart: Chart, selected: string[]) {
  const active = new Set(chart.getIndicators().map(indicator => indicator.id));
  for (const { name, calcParams, price } of studies) {
    if (selected.includes(name)) {
      if (!active.has(name)) chart.createIndicator({
        id: name, name, paneId: price ? 'candle_pane' : 'study-' + name,
        ...(calcParams && { calcParams }),
      }, true);
    } else if (active.has(name)) chart.removeIndicator({ id: name });
  }
}

const upColor = '#25c39a';
const downColor = '#f26c78';
registerOverlay({
  name: 'marketSignal', totalStep: 2, needDefaultPointFigure: false,
  needDefaultXAxisFigure: false, needDefaultYAxisFigure: false,
  createPointFigures: ({ coordinates, overlay }) => {
    const [point] = coordinates;
    if (!point) return [];
    const { x, y } = point;
    const label = String(overlay.extendData);
    const buy = label.includes('Buy');
    const hold = label === 'Hold';
    const offset = buy ? 1 : -1;
    return [{
      type: 'text', ignoreEvent: true,
      attrs: { x, y: y + offset * 14, text: label === 'RSI Buy' ? '▲' : label === 'RSI Sell' ? '▼' : label, align: 'center', baseline: 'middle' },
      styles: { color: hold ? '#ffc65a' : buy ? upColor : downColor, backgroundColor: '#0c1420ef', size: 12, weight: 'bold' },
    }];
  },
});

export function setSignals(chart: Chart, bars: KLineData[], prediction?: string, origin?: string) {
  chart.removeOverlay({ groupId: 'signals' });
  if (!prediction) return;
  const signals: OverlayCreate[] = [];
  const timestamp = origin ? Date.parse(origin) : bars.at(-1)?.timestamp;
  bars.forEach((bar, index) => {
    if (timestamp == null || bar.timestamp > timestamp) return;
    const previous = bars[index - 1]?.rsi;
    const current = bar.rsi;
    let signal = '';
    if (bar.timestamp === timestamp) signal = prediction;
    else if (typeof previous === 'number' && typeof current === 'number') {
      if (previous < 30 && current >= 30) signal = 'RSI Buy';
      if (previous > 70 && current <= 70) signal = 'RSI Sell';
    }
    if (signal) signals.push({
      name: 'marketSignal', groupId: 'signals', lock: true, extendData: signal,
      points: [{ timestamp: bar.timestamp, value: signal.includes('Buy') ? bar.low : bar.high }],
    });
  });
  if (signals.length) chart.createOverlay(signals);
}

export function createChart(element: HTMLElement, symbol: string, interval: Interval, precision: number) {
  const intraday = ['minute', 'hour'].includes(intervals[interval].type);
  const chart = init(element, {
    locale: 'en-US', timezone: intraday ? 'Asia/Kolkata' : 'UTC',
    styles: 'dark', hotkey: { enabled: false },
    layout: { pane: { height: 96, minHeight: 48 }, barSpaceLimit: { min: 0.08, max: 54 } },
  });
  if (!chart) throw new Error('Chart could not be initialized.');
  const grid = { color: '#202c3d', style: 'solid' } as const;
  const axis = { tickText: { color: '#a0afc1' }, axisLine: { color: grid.color } };
  chart.setStyles({
    grid: { horizontal: grid, vertical: grid },
    xAxis: axis, yAxis: axis, separator: { color: '#293548' },
    candle: {
      bar: { upColor, upBorderColor: upColor, upWickColor: upColor, downColor, downBorderColor: downColor, downWickColor: downColor },
      priceMark: { last: { upColor, downColor }, high: { show: false }, low: { show: false } },
      tooltip: {
        title: { color: '#e6eef9' },
        legend: { color: '#b5c4d6', template: [
          { title: '', value: '{time}' }, { title: 'O ', value: '{open}' }, { title: 'H ', value: '{high}' },
          { title: 'L ', value: '{low}' }, { title: 'C ', value: '{close}' },
        ] },
      },
    },
  });
  chart.setSymbol({ ticker: symbol === 'GC=F' ? 'GC=F' : displaySymbol(symbol), pricePrecision: precision, volumePrecision: 0 });
  chart.setPeriod(intervals[interval]);
  chart.setOffsetRightDistance(38);
  return chart;
}

export function setChartType(chart: Chart, type: ChartType) {
  chart.setStyles({ candle: {
    type: type === 'line' ? 'area' : type,
    area: { lineColor: '#60afff', point: { animation: false },
      backgroundColor: type === 'line' ? 'transparent' : 'rgba(64, 156, 255, 0.14)' },
  } });
}

export function setWindow(chart: Chart, days?: number) {
  const data = chart.getDataList();
  if (!data.length) return;
  const width = chart.getSize('candle_pane', 'main')?.width ?? 0;
  const start = days ? data[data.length - 1].timestamp - days * 86400000 : 0;
  const count = days === undefined ? 84 : data.length - data.findIndex(bar => bar.timestamp >= start);
  chart.setBarSpace(Math.min(54, Math.max(0.08, (width - 38) / count)));
  chart.scrollToRealTime();
}

export function saveImage(chart: Chart, symbol: string, interval: Interval) {
  const link = document.createElement('a');
  link.href = chart.getConvertPictureUrl(true, 'png', '#0c1420');
  link.download = symbol + '-' + interval + '.png';
  link.click();
}
