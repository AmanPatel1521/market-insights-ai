import type { Metadata } from 'next';
import DashboardClient from './DashboardClient';

export const metadata: Metadata = {
  title: 'Dashboard — Market Insights AI',
  description: 'AI-powered trading dashboard with real-time signals, candlestick charts, and chart image analysis for Indian equities.',
};

export default function DashboardPage() {
  return <DashboardClient />;
}
