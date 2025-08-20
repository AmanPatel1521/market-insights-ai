'use client';

import { createChart, ColorType, Time } from 'lightweight-charts';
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

interface TradingViewChartProps {
  data: CandlestickData[];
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
}

export const TradingViewChart: React.FC<TradingViewChartProps> = (props) => {
  const {
    data,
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
      backgroundColor = 'white',
      lineColor = '#2962FF',
      textColor = 'black',
      areaTopColor = '#2962FF',
      areaBottomColor = 'rgba(41, 98, 255, 0.28)',
    } = {},
  } = props;

  const chartContainerRef = useRef<HTMLDivElement>(null);

  useEffect(
    () => {
      const handleResize = () => {
        if (chartContainerRef.current) {
          chart.applyOptions({ width: chartContainerRef.current.clientWidth });
        }
      };

      if (!chartContainerRef.current) {
        return; // Return early if ref is not attached
      }

      const chart = createChart(chartContainerRef.current, {
        layout: {
          background: { type: ColorType.Solid, color: backgroundColor },
          textColor,
        },
        width: chartContainerRef.current.clientWidth,
        height: 400,
      });
      chart.timeScale().fitContent();

      const candlestickSeries = chart.addCandlestickSeries({
        upColor: '#26a69a',
        downColor: '#ef5350',
        borderDownColor: '#ef5350',
        borderUpColor: '#26a69a',
        wickDownColor: '#ef5350',
        wickUpColor: '#26a69a',
      });
      candlestickSeries.setData(data);

      if (visibleIndicators.rsi) {
        const rsiSeries = chart.addLineSeries({ color: '#FFC107', lineWidth: 2 });
        if (rsiData) {
          rsiSeries.setData(rsiData);
        }
      }
      if (visibleIndicators.macd) {
        const macdSeries = chart.addLineSeries({ color: '#2196F3', lineWidth: 2 });
        if (macdData) {
          macdSeries.setData(macdData);
        }
        const macdSignalSeries = chart.addLineSeries({ color: '#F44336', lineWidth: 2 });
        if (macdSignalData) {
          macdSignalSeries.setData(macdSignalData);
        }
      }
      if (visibleIndicators.sma) {
        const sma20Series = chart.addLineSeries({ color: '#E91E63', lineWidth: 2 });
        if (sma20Data) {
          sma20Series.setData(sma20Data);
        }
        const sma50Series = chart.addLineSeries({ color: '#9C27B0', lineWidth: 2 });
        if (sma50Data) {
          sma50Series.setData(sma50Data);
        }
        const sma200Series = chart.addLineSeries({ color: '#673AB7', lineWidth: 2 });
        if (sma200Data) {
          sma200Series.setData(sma200Data);
        }
      }
      if (visibleIndicators.ema) {
        const ema12Series = chart.addLineSeries({ color: '#4CAF50', lineWidth: 2 });
        if (ema12Data) {
          ema12Series.setData(ema12Data);
        }
        const ema26Series = chart.addLineSeries({ color: '#FF9800', lineWidth: 2 });
        if (ema26Data) {
          ema26Series.setData(ema26Data);
        }
      }
      if (visibleIndicators.bb) {
        const bbUpperSeries = chart.addLineSeries({ color: '#00BCD4', lineWidth: 2 });
        if (bbUpperData) {
          bbUpperSeries.setData(bbUpperData);
        }
        const bbMiddleSeries = chart.addLineSeries({ color: '#009688', lineWidth: 2 });
        if (bbMiddleData) {
          bbMiddleSeries.setData(bbMiddleData);
        }
        const bbLowerSeries = chart.addLineSeries({ color: '#00BCD4', lineWidth: 2 });
        if (bbLowerData) {
          bbLowerSeries.setData(bbLowerData);
        }
      }
      if (visibleIndicators.stoch) {
        const stochKSeries = chart.addLineSeries({ color: '#CDDC39', lineWidth: 2 });
        if (stochKData) {
          stochKSeries.setData(stochKData);
        }
        const stochDSeries = chart.addLineSeries({ color: '#FFEB3B', lineWidth: 2 });
        if (stochDData) {
          stochDSeries.setData(stochDData);
        }
      }
      if (visibleIndicators.adx) {
        const adxSeries = chart.addLineSeries({ color: '#795548', lineWidth: 2 });
        if (adxData) {
          adxSeries.setData(adxData);
        }
      }
      if (visibleIndicators.cci) {
        const cciSeries = chart.addLineSeries({ color: '#9E9E9E', lineWidth: 2 });
        if (cciData) {
          cciSeries.setData(cciData);
        }
      }
      if (visibleIndicators.ichimoku) {
        const ichimokuASeries = chart.addLineSeries({ color: '#607D8B', lineWidth: 2 });
        if (ichimokuAData) {
          ichimokuASeries.setData(ichimokuAData);
        }
        const ichimokuBSeries = chart.addLineSeries({ color: '#000000', lineWidth: 2 });
        if (ichimokuBData) {
          ichimokuBSeries.setData(ichimokuBData);
        }
        const ichimokuBaseLineSeries = chart.addLineSeries({ color: '#F44336', lineWidth: 2 });
        if (ichimokuBaseLineData) {
          ichimokuBaseLineSeries.setData(ichimokuBaseLineData);
        }
        const ichimokuConversionLineSeries = chart.addLineSeries({ color: '#2196F3', lineWidth: 2 });
        if (ichimokuConversionLineData) {
          ichimokuConversionLineSeries.setData(ichimokuConversionLineData);
        }

      window.addEventListener('resize', handleResize);

      return () => {
        window.removeEventListener('resize', handleResize);

        chart.remove();
      };
    },
        [props.data, props.visibleIndicators, props.rsiData, props.macdData, props.macdSignalData, props.sma20Data, props.sma50Data, props.sma200Data, props.ema12Data, props.ema26Data, props.bbUpperData, props.bbMiddleData, props.bbLowerData, props.stochKData, props.stochDData, props.adxData, props.cciData, props.ichimokuAData, props.ichimokuBData, props.ichimokuBaseLineData, props.ichimokuConversionLineData, props.colors]
  );

  return (
    <div ref={chartContainerRef} />
  );
};