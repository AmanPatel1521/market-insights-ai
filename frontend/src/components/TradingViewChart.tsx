'use client';

import { createChart, ColorType, Time, SeriesMarker, ISeriesApi } from 'lightweight-charts';
import { useEffect, useRef } from 'react';
import type { MarketStock } from '@/lib/marketSymbols';

interface ChartData {
  time: Time;
  value: number;
}

interface CandlestickData {
  time: Time;
  open: number;
  high: number;
  low: number;
  close: number;
}

export interface ChartMarker {
  time: Time;
  position: 'aboveBar' | 'belowBar' | 'inBar';
  color: string;
  shape: 'arrowUp' | 'arrowDown' | 'circle' | 'square';
  text?: string;
}

interface TradingViewChartProps {
  data: CandlestickData[];
  quote?: MarketStock | null;
  markers?: ChartMarker[];
  rsiData?: ChartData[];
  macdData?: ChartData[];
  macdSignalData?: ChartData[];
  sma20Data?: ChartData[];
  sma50Data?: ChartData[];
  sma200Data?: ChartData[];
  ema12Data?: ChartData[];
  ema26Data?: ChartData[];
  bbUpperData?: ChartData[];
  bbMiddleData?: ChartData[];
  bbLowerData?: ChartData[];
  stochKData?: ChartData[];
  stochDData?: ChartData[];
  adxData?: ChartData[];
  cciData?: ChartData[];
  ichimokuAData?: ChartData[];
  ichimokuBData?: ChartData[];
  ichimokuBaseLineData?: ChartData[];
  ichimokuConversionLineData?: ChartData[];
  visibleIndicators: {
    rsi: boolean;
    macd: boolean;
    sma: boolean;
    ema: boolean;
    bb: boolean;
    stoch: boolean;
    adx: boolean;
    cci: boolean;
    ichimoku: boolean;
  };
  colors?: {
    backgroundColor?: string;
    lineColor?: string;
    textColor?: string;
    areaTopColor?: string;
    areaBottomColor?: string;
  };
  height?: number;
}

export const TradingViewChart: React.FC<TradingViewChartProps> = (props) => {
  const {
    data,
    quote,
    markers,
    rsiData,
    macdData,
    macdSignalData,
    sma20Data,
    sma50Data,
    sma200Data,
    ema12Data,
    ema26Data,
    bbUpperData,
    bbMiddleData,
    bbLowerData,
    stochKData,
    stochDData,
    adxData,
    cciData,
    ichimokuAData,
    ichimokuBData,
    ichimokuBaseLineData,
    ichimokuConversionLineData,
    visibleIndicators,
    colors: {
      backgroundColor = '#0D1526',
      textColor = '#64748B',
    } = {},
    height = 420,
  } = props;

  const chartContainerRef = useRef<HTMLDivElement>(null);
  const series = useRef<ISeriesApi<'Candlestick'> | null>(null);
  const lastBar = useRef<CandlestickData | undefined>(undefined);

  useEffect(() => {
    if (!chartContainerRef.current || !data.length) return;

    const container = chartContainerRef.current;

    const chart = createChart(container, {
      layout: {
        background: { type: ColorType.Solid, color: backgroundColor },
        textColor,
      },
      width: container.clientWidth,
      height,
      grid: {
        vertLines: { color: 'rgba(59, 130, 246, 0.06)' },
        horzLines: { color: 'rgba(59, 130, 246, 0.06)' },
      },
      crosshair: {
        vertLine: { color: 'rgba(59, 130, 246, 0.5)', width: 1, style: 1 },
        horzLine: { color: 'rgba(59, 130, 246, 0.5)', width: 1, style: 1 },
      },
      timeScale: {
        borderColor: 'rgba(59, 130, 246, 0.1)',
        timeVisible: true,
        rightOffset: 5,
      },
      rightPriceScale: {
        borderColor: 'rgba(59, 130, 246, 0.1)',
      },
    });
    chart.timeScale().fitContent();

    const handleResize = () => {
      if (chartContainerRef.current) {
        chart.applyOptions({ width: chartContainerRef.current.clientWidth });
      }
    };

    const candlestickSeries = chart.addCandlestickSeries({
      priceFormat: data[data.length - 1].close < 1
        ? { type: 'price', precision: 4, minMove: 0.0001 }
        : { type: 'price', precision: 2, minMove: 0.01 },
      upColor: '#10B981',
      downColor: '#EF4444',
      borderDownColor: '#EF4444',
      borderUpColor: '#10B981',
      wickDownColor: '#EF4444',
      wickUpColor: '#10B981',
    });
    // Lightweight Charts normalizes ISO dates in place. Preserve our day keys.
    candlestickSeries.setData(data.map(bar => ({ ...bar })));
    series.current = candlestickSeries;
    lastBar.current = data[data.length - 1];

    // BUY/SELL AI signal markers
    if (markers && markers.length > 0) {
      const sorted = [...markers].sort((a, b) => {
        const ta = typeof a.time === 'string' ? a.time : String(a.time);
        const tb = typeof b.time === 'string' ? b.time : String(b.time);
        return ta.localeCompare(tb);
      });
      candlestickSeries.setMarkers(sorted as SeriesMarker<Time>[]);
    }

    // Moving averages always visible in dashboard mode
    if (visibleIndicators.sma) {
      if (sma20Data?.length) {
        chart.addLineSeries({ color: '#A855F7', lineWidth: 1, title: 'SMA20' }).setData(sma20Data);
      }
      if (sma50Data?.length) {
        chart.addLineSeries({ color: '#3B82F6', lineWidth: 1, title: 'SMA50' }).setData(sma50Data);
      }
      if (sma200Data?.length) {
        chart.addLineSeries({ color: '#F59E0B', lineWidth: 1, title: 'SMA200' }).setData(sma200Data);
      }
    }
    if (visibleIndicators.ema) {
      if (ema12Data?.length) chart.addLineSeries({ color: '#4CAF50', lineWidth: 1 }).setData(ema12Data);
      if (ema26Data?.length) chart.addLineSeries({ color: '#FF9800', lineWidth: 1 }).setData(ema26Data);
    }
    // Oscillators have different units. Keep each on its own scale below price.
    const oscillators = [
      { id: 'rsi', lines: [[rsiData, '#FFC107']] },
      { id: 'macd', lines: [[macdData, '#2196F3'], [macdSignalData, '#F44336']] },
      { id: 'stoch', lines: [[stochKData, '#CDDC39'], [stochDData, '#FFEB3B']] },
      { id: 'adx', lines: [[adxData, '#D8A891']] },
      { id: 'cci', lines: [[cciData, '#CCC']] },
    ] as const;
    const enabled = oscillators.filter(item => visibleIndicators[item.id] && item.lines.some(([points]) => points?.length));
    if (enabled.length) {
      const paneHeight = 94;
      const total = height + enabled.length * paneHeight;
      chart.applyOptions({ height: total });
      chart.priceScale('right').applyOptions({ scaleMargins: { top: 0.07, bottom: (total - height + 20) / total } });
      enabled.forEach(({ id, lines }, index) => {
        lines.forEach(([points, color], lineIndex) => {
          if (!points?.length) return;
          chart.addLineSeries({
            priceScaleId: id, color, lineWidth: 1, priceLineVisible: false,
            title: lineIndex ? '' : id.toUpperCase(), lastValueVisible: !lineIndex,
          }).setData(points);
        });
        chart.priceScale(id).applyOptions({ scaleMargins: {
          top: (height + index * paneHeight + 8) / total,
          bottom: ((enabled.length - index - 1) * paneHeight + 10) / total,
        } });
      });
    }
    if (visibleIndicators.bb) {
      if (bbUpperData?.length) chart.addLineSeries({ color: 'rgba(0,188,212,0.6)', lineWidth: 1 }).setData(bbUpperData);
      if (bbMiddleData?.length) chart.addLineSeries({ color: 'rgba(0,150,136,0.6)', lineWidth: 1 }).setData(bbMiddleData);
      if (bbLowerData?.length) chart.addLineSeries({ color: 'rgba(0,188,212,0.6)', lineWidth: 1 }).setData(bbLowerData);
    }
    if (visibleIndicators.ichimoku) {
      if (ichimokuAData?.length) chart.addLineSeries({ color: '#607D8B', lineWidth: 1 }).setData(ichimokuAData);
      if (ichimokuBData?.length) chart.addLineSeries({ color: '#546E7A', lineWidth: 1 }).setData(ichimokuBData);
      if (ichimokuBaseLineData?.length) chart.addLineSeries({ color: '#F44336', lineWidth: 1 }).setData(ichimokuBaseLineData);
      if (ichimokuConversionLineData?.length) chart.addLineSeries({ color: '#2196F3', lineWidth: 1 }).setData(ichimokuConversionLineData);
    }

    const resizeObserver = new ResizeObserver(() => handleResize());
    resizeObserver.observe(container);

    return () => {
      resizeObserver.disconnect();
      series.current = null;
      chart.remove();
    };
  // Indicator arrays are derived from the same history as data.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data, markers, visibleIndicators, backgroundColor, textColor, height]);

  useEffect(() => {
    const day = quote?.price_date;
    const previous = lastBar.current;
    if (!series.current || !previous || !quote || !day || day < String(previous.time)) return;
    const bar = previous.time === day ? previous : undefined;
    const open = bar?.open ?? quote.quote_open ?? quote.price;
    const current = {
      time: day, open, close: quote.price,
      high: Math.max(open, quote.price, bar?.high ?? open, quote.quote_high ?? open),
      low: Math.min(open, quote.price, bar?.low ?? open, quote.quote_low ?? open),
    };
    series.current.update({ ...current });
    lastBar.current = current;
  }, [quote, data, markers, visibleIndicators, backgroundColor, textColor, height]);

  return <div ref={chartContainerRef} style={{ width: '100%' }} />;
};
