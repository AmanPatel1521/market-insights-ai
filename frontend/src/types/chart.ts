import { Time } from 'lightweight-charts';

export interface ChartData {
  time: Time;
  value: number;
}

export interface CandlestickData {
  time: Time;
  open: number;
  high: number;
  low: number;
  close: number;
}
