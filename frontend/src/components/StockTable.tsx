"use client";

import {
  Typography,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Paper,
  Select,
  MenuItem,
  FormControl,
  InputLabel,
  SelectChangeEvent,
  Box,
  Chip,
  Skeleton,
  Tooltip,
} from "@mui/material";
import TrendingUpIcon from "@mui/icons-material/TrendingUp";
import TrendingDownIcon from "@mui/icons-material/TrendingDown";
import RemoveIcon from "@mui/icons-material/Remove";
import ArrowDropUpIcon from "@mui/icons-material/ArrowDropUp";
import ArrowDropDownIcon from "@mui/icons-material/ArrowDropDown";
import { useRouter } from "next/navigation";
import { useState, useEffect, useMemo } from "react";
import { useStockWS } from "@/contexts/StockWSContext";

interface Stock {
  symbol: string;
  name: string;
  price: number;
  change: number;
  prediction: string;
  predicted_price?: number;
  predicted_date?: string;
}

interface StockTableProps {
  initialStocks: Stock[];
  loading: boolean;
  // Note: priceRange / onPriceRangeChange removed — filtering is HomePage's responsibility
}

const PREDICTION_ORDER: Record<string, number> = {
  "Strong Buy": 5,
  "Buy": 4,
  "Hold": 3,
  "Sell": 2,
  "Strong Sell": 1,
};

function getPredictionStyle(prediction: string) {
  const map: Record<string, { bg: string; color: string; border: string }> = {
    "Strong Buy": { bg: "rgba(16,185,129,0.2)", color: "#34D399", border: "rgba(52,211,153,0.35)" },
    "Buy": { bg: "rgba(16,185,129,0.12)", color: "#6EE7B7", border: "rgba(110,231,183,0.25)" },
    "Hold": { bg: "rgba(245,158,11,0.15)", color: "#FCD34D", border: "rgba(252,211,77,0.25)" },
    "Sell": { bg: "rgba(239,68,68,0.12)", color: "#FCA5A5", border: "rgba(252,165,165,0.25)" },
    "Strong Sell": { bg: "rgba(239,68,68,0.2)", color: "#F87171", border: "rgba(248,113,113,0.35)" },
  };
  return map[prediction] ?? { bg: "rgba(71,85,105,0.2)", color: "#94A3B8", border: "rgba(148,163,184,0.2)" };
}

function PredictionChip({ prediction }: { prediction: string }) {
  const style = getPredictionStyle(prediction);
  return (
    <Chip
      label={prediction}
      size="small"
      sx={{
        background: style.bg,
        color: style.color,
        border: `1px solid ${style.border}`,
        fontWeight: 600,
        fontSize: "0.73rem",
        borderRadius: "6px",
        height: 24,
      }}
    />
  );
}

function ChangeCell({ price, change }: { price: number; change: number }) {
  const pct = price > 0 ? ((change / (price - change)) * 100) : 0;
  const isUp = change >= 0;
  return (
    <Box sx={{ display: "flex", alignItems: "center", gap: 0.5 }}>
      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          gap: 0.25,
          px: 0.75,
          py: "1px",
          borderRadius: "5px",
          background: isUp ? "rgba(16, 185, 129, 0.12)" : "rgba(239, 68, 68, 0.12)",
          border: `1px solid ${isUp ? "rgba(16, 185, 129, 0.2)" : "rgba(239, 68, 68, 0.2)"}`,
        }}
      >
        {change === 0 ? (
          <RemoveIcon sx={{ fontSize: 13, color: "#94A3B8" }} />
        ) : isUp ? (
          <ArrowDropUpIcon sx={{ fontSize: 16, color: "#10B981", ml: -0.5 }} />
        ) : (
          <ArrowDropDownIcon sx={{ fontSize: 16, color: "#EF4444", ml: -0.5 }} />
        )}
        <Typography
          variant="caption"
          sx={{
            fontFamily: "'JetBrains Mono', monospace",
            fontWeight: 600,
            fontSize: "0.8rem",
            color: isUp ? "#10B981" : "#EF4444",
          }}
        >
          {Math.abs(pct).toFixed(2)}%
        </Typography>
      </Box>
    </Box>
  );
}

function SkeletonRows({ count }: { count: number }) {
  return (
    <>
      {Array.from({ length: count }).map((_, i) => (
        <TableRow key={i}>
          <TableCell><Skeleton variant="text" width={80} sx={{ bgcolor: "rgba(59,130,246,0.07)" }} /></TableCell>
          <TableCell><Skeleton variant="text" width={200} sx={{ bgcolor: "rgba(59,130,246,0.07)" }} /></TableCell>
          <TableCell><Skeleton variant="text" width={80} sx={{ bgcolor: "rgba(59,130,246,0.07)" }} /></TableCell>
          <TableCell><Skeleton variant="text" width={70} sx={{ bgcolor: "rgba(59,130,246,0.07)" }} /></TableCell>
          <TableCell><Skeleton variant="rounded" width={80} height={24} sx={{ bgcolor: "rgba(59,130,246,0.07)" }} /></TableCell>
          <TableCell><Skeleton variant="text" width={90} sx={{ bgcolor: "rgba(59,130,246,0.07)" }} /></TableCell>
        </TableRow>
      ))}
    </>
  );
}

export default function StockTable({ initialStocks, loading }: StockTableProps) {
  const router = useRouter();
  const [stocks, setStocks] = useState<Stock[]>(initialStocks);
  const [sort, setSort] = useState("prediction");

  useEffect(() => { setStocks(initialStocks); }, [initialStocks]);

  // ── Use shared WS context (no local WebSocket opened here) ──
  const { lastMessage } = useStockWS();
  useEffect(() => {
    if (!lastMessage) return;
    const updatedStocks: Stock[] = JSON.parse(lastMessage.data);
    setStocks((prev) => {
      const map = new Map(prev.map(s => [s.symbol, s]));
      updatedStocks.forEach(s => map.set(s.symbol, s));
      return Array.from(map.values());
    });
  }, [lastMessage]);

  const handleSortChange = (e: SelectChangeEvent) => setSort(e.target.value);
  const handleRowClick = (symbol: string) => router.push(`/stock/${symbol}`);

  const sortedStocks = useMemo(() => [...stocks].sort((a, b) => {
    if (sort === "prediction") return (PREDICTION_ORDER[b.prediction] ?? 0) - (PREDICTION_ORDER[a.prediction] ?? 0);
    if (sort === "change_desc") return b.change - a.change;
    if (sort === "change_asc") return a.change - b.change;
    if (sort === "price_desc") return b.price - a.price;
    if (sort === "price_asc") return a.price - b.price;
    if (sort === "symbol_asc") return a.symbol.localeCompare(b.symbol);
    if (sort === "symbol_desc") return b.symbol.localeCompare(a.symbol);
    return 0;
  }), [stocks, sort]);

  return (
    <Box>
      {/* Controls */}
      <Box
        sx={{
          display: "flex",
          gap: 2,
          mb: 3,
          flexWrap: "wrap",
          alignItems: "center",
          justifyContent: "flex-end",
        }}
      >
        <FormControl size="small" sx={{ minWidth: 180 }}>
          <InputLabel>Sort by</InputLabel>
          <Select value={sort} label="Sort by" onChange={handleSortChange}>
            <MenuItem value="prediction">Signal Strength</MenuItem>
            <MenuItem value="change_desc">Change % — High to Low</MenuItem>
            <MenuItem value="change_asc">Change % — Low to High</MenuItem>
            <MenuItem value="price_desc">Price — High to Low</MenuItem>
            <MenuItem value="price_asc">Price — Low to High</MenuItem>
            <MenuItem value="symbol_asc">Symbol — A to Z</MenuItem>
            <MenuItem value="symbol_desc">Symbol — Z to A</MenuItem>
          </Select>
        </FormControl>
      </Box>

      {/* Count badge */}
      <Box sx={{ mb: 1.5, display: "flex", alignItems: "center", gap: 1 }}>
        <Typography variant="caption" sx={{ color: "#475569", textTransform: "uppercase", letterSpacing: "0.06em", fontSize: "0.72rem" }}>
          Showing
        </Typography>
        <Box
          sx={{
            background: "rgba(37, 99, 235, 0.15)",
            color: "#3B82F6",
            border: "1px solid rgba(59, 130, 246, 0.3)",
            borderRadius: "20px",
            px: 1.5,
            py: 0.1,
            fontSize: "0.75rem",
            fontWeight: 700,
            fontFamily: "'JetBrains Mono', monospace",
          }}
        >
          {loading ? "..." : sortedStocks.length}
        </Box>
        <Typography variant="caption" sx={{ color: "#475569", fontSize: "0.72rem", textTransform: "uppercase", letterSpacing: "0.06em" }}>
          results
        </Typography>
      </Box>

      {/* Table */}
      <TableContainer
        component={Paper}
        sx={{
          borderRadius: "16px",
          background: "rgba(13, 21, 38, 0.85)",
          backdropFilter: "blur(20px)",
          border: "1px solid rgba(59, 130, 246, 0.12)",
          overflow: "hidden",
        }}
      >
        <Table size="medium" aria-label="Stock market data table">
          <TableHead>
            <TableRow>
              <TableCell>Symbol</TableCell>
              <TableCell>Company</TableCell>
              <TableCell align="right">Price (₹)</TableCell>
              <TableCell>Change</TableCell>
              <TableCell>AI Signal</TableCell>
              <TableCell align="right">Target Price</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {loading ? (
              <SkeletonRows count={8} />
            ) : sortedStocks.length === 0 ? (
              <TableRow>
                <TableCell colSpan={6}>
                  <Box sx={{ textAlign: "center", py: 8, color: "#475569" }}>
                    <Typography variant="body1" sx={{ mb: 1, fontWeight: 500 }}>No stocks found</Typography>
                    <Typography variant="body2" sx={{ color: "#334155" }}>Try a different search or filter</Typography>
                  </Box>
                </TableCell>
              </TableRow>
            ) : (
              sortedStocks.map((stock) => (
                <TableRow
                  key={stock.symbol}
                  onClick={() => handleRowClick(stock.symbol)}
                  tabIndex={0}
                  role="button"
                  aria-label={`View details for ${stock.name}`}
                  onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") handleRowClick(stock.symbol); }}
                  sx={{ cursor: "pointer" }}
                >
                  {/* Symbol */}
                  <TableCell>
                    <Box sx={{ display: "flex", alignItems: "center", gap: 1 }}>
                      <Box
                        sx={{
                          width: 32,
                          height: 32,
                          borderRadius: "8px",
                          background: "linear-gradient(135deg, rgba(37,99,235,0.25) 0%, rgba(14,165,233,0.15) 100%)",
                          border: "1px solid rgba(59,130,246,0.2)",
                          display: "flex",
                          alignItems: "center",
                          justifyContent: "center",
                          flexShrink: 0,
                        }}
                      >
                        <Typography
                          sx={{
                            fontFamily: "'JetBrains Mono', monospace",
                            fontSize: "0.6rem",
                            fontWeight: 700,
                            color: "#3B82F6",
                            letterSpacing: "0.02em",
                          }}
                        >
                          {stock.symbol.replace(".NS", "").replace(".BO", "").slice(0, 3)}
                        </Typography>
                      </Box>
                      <Box>
                        <Typography
                          sx={{
                            fontFamily: "'JetBrains Mono', monospace",
                            fontWeight: 600,
                            fontSize: "0.8rem",
                            color: "#F1F5F9",
                          }}
                        >
                          {stock.symbol.replace(".NS", "").replace(".BO", "")}
                        </Typography>
                        <Typography sx={{ fontSize: "0.65rem", color: "#475569" }}>
                          {stock.symbol.endsWith(".NS") ? "NSE" : stock.symbol.endsWith(".BO") ? "BSE" : ""}
                        </Typography>
                      </Box>
                    </Box>
                  </TableCell>

                  {/* Name */}
                  <TableCell>
                    <Tooltip title={stock.name} placement="top-start" arrow>
                      <Typography
                        noWrap
                        sx={{
                          color: "#94A3B8",
                          fontSize: "0.85rem",
                          maxWidth: { xs: 150, md: 280 },
                          overflow: "hidden",
                          textOverflow: "ellipsis",
                        }}
                      >
                        {stock.name}
                      </Typography>
                    </Tooltip>
                  </TableCell>

                  {/* Price */}
                  <TableCell align="right">
                    <Typography
                      sx={{
                        fontFamily: "'JetBrains Mono', monospace",
                        fontWeight: 600,
                        fontSize: "0.9rem",
                        color: "#F1F5F9",
                      }}
                    >
                      ₹{stock.price.toFixed(2)}
                    </Typography>
                  </TableCell>

                  {/* Change */}
                  <TableCell>
                    <ChangeCell price={stock.price} change={stock.change} />
                  </TableCell>

                  {/* Prediction */}
                  <TableCell>
                    <Box sx={{ display: "flex", alignItems: "center", gap: 1 }}>
                      {stock.prediction.includes("Buy") ? (
                        <TrendingUpIcon sx={{ fontSize: 14, color: "#10B981" }} />
                      ) : stock.prediction.includes("Sell") ? (
                        <TrendingDownIcon sx={{ fontSize: 14, color: "#EF4444" }} />
                      ) : (
                        <RemoveIcon sx={{ fontSize: 14, color: "#F59E0B" }} />
                      )}
                      <PredictionChip prediction={stock.prediction} />
                    </Box>
                  </TableCell>

                  {/* Target price */}
                  <TableCell align="right">
                    {stock.predicted_price ? (
                      <Box>
                        <Typography
                          sx={{
                            fontFamily: "'JetBrains Mono', monospace",
                            fontWeight: 600,
                            fontSize: "0.85rem",
                            color: stock.predicted_price > stock.price ? "#10B981" : "#EF4444",
                          }}
                        >
                          ₹{stock.predicted_price.toFixed(2)}
                        </Typography>
                        <Typography sx={{ fontSize: "0.65rem", color: "#334155" }}>next day</Typography>
                      </Box>
                    ) : (
                      <Typography sx={{ color: "#334155", fontSize: "0.8rem" }}>—</Typography>
                    )}
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </TableContainer>

      {/* Footer note */}
      {!loading && sortedStocks.length > 0 && (
        <Box sx={{ mt: 3, display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 1 }}>
          <Typography variant="caption" sx={{ color: "#334155", fontSize: "0.72rem" }}>
            ⚠ AI predictions are for informational purposes only. Not financial advice.
          </Typography>
          <Typography variant="caption" sx={{ color: "#334155", fontFamily: "'JetBrains Mono', monospace", fontSize: "0.7rem" }}>
            Data via Yahoo Finance
          </Typography>
        </Box>
      )}
    </Box>
  );
}
