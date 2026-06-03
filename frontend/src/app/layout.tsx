import type { Metadata } from "next";
import "./globals.css";
import ThemeRegistry from "@/components/ThemeRegistry";
import { StockWSProvider } from "@/contexts/StockWSContext";

export const metadata: Metadata = {
  title: {
    default: "Market Insights AI — Smart Stock Predictions",
    template: "%s | Market Insights AI",
  },
  description:
    "AI-powered stock market analysis and predictions. Get real-time buy/sell signals, technical indicators, and chart pattern recognition for Indian stocks.",
  keywords: ["stock market", "AI predictions", "technical analysis", "NSE", "BSE", "India stocks", "stock signals"],
  openGraph: {
    title: "Market Insights AI",
    description: "AI-powered stock market predictions for Indian equities",
    type: "website",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <head>
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <meta name="theme-color" content="#080C14" />
      </head>
      <body>
        {/* StockWSProvider opens ONE shared WebSocket for the whole app */}
        <StockWSProvider>
          <ThemeRegistry>{children}</ThemeRegistry>
        </StockWSProvider>
      </body>
    </html>
  );
}
