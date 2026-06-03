'use client';

import { createChart, ColorType, Time, SeriesMarker } from 'lightweight-charts';
import { useEffect, useRef } from 'react';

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
      upColor: '#10B981',
      downColor: '#EF4444',
      borderDownColor: '#EF4444',
      borderUpColor: '#10B981',
      wickDownColor: '#EF4444',
      wickUpColor: '#10B981',
    });
    candlestickSeries.setData(data);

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
    if (visibleIndicators.rsi) {
      if (rsiData?.length) chart.addLineSeries({ color: '#FFC107', lineWidth: 2 }).setData(rsiData);
    }
    if (visibleIndicators.macd) {
      if (macdData?.length) chart.addLineSeries({ color: '#2196F3', lineWidth: 2 }).setData(macdData);
      if (macdSignalData?.length) chart.addLineSeries({ color: '#F44336', lineWidth: 2 }).setData(macdSignalData);
    }
    if (visibleIndicators.bb) {
      if (bbUpperData?.length) chart.addLineSeries({ color: 'rgba(0,188,212,0.6)', lineWidth: 1 }).setData(bbUpperData);
      if (bbMiddleData?.length) chart.addLineSeries({ color: 'rgba(0,150,136,0.6)', lineWidth: 1 }).setData(bbMiddleData);
      if (bbLowerData?.length) chart.addLineSeries({ color: 'rgba(0,188,212,0.6)', lineWidth: 1 }).setData(bbLowerData);
    }
    if (visibleIndicators.stoch) {
      if (stochKData?.length) chart.addLineSeries({ color: '#CDDC39', lineWidth: 2 }).setData(stochKData);
      if (stochDData?.length) chart.addLineSeries({ color: '#FFEB3B', lineWidth: 2 }).setData(stochDData);
    }
    if (visibleIndicators.adx) {
      if (adxData?.length) chart.addLineSeries({ color: '#795548', lineWidth: 2 }).setData(adxData);
    }
    if (visibleIndicators.cci) {
      if (cciData?.length) chart.addLineSeries({ color: '#9E9E9E', lineWidth: 2 }).setData(cciData);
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
      chart.remove();
    };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data, markers, visibleIndicators, props.colors, height]);

  return <div ref={chartContainerRef} style={{ width: '100%' }} />;
};
