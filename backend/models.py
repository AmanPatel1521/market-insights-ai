from pydantic import BaseModel
from typing import List, Optional

# Pydantic Models
class Stock(BaseModel):
    symbol: str
    name: str
    price: float
    change: float            # raw float; format as % only in the UI layer
    prediction: str
    experimental_signal: Optional[str] = None
    experimental_cutoff: Optional[float] = None
    predicted_price: Optional[float] = None
    predicted_date: Optional[str] = None
    predicted_change_pct: Optional[float] = None
    news_sentiment: Optional[float] = None
    news_matches: Optional[int] = None
    price_date: Optional[str] = None
    snapshot_time: Optional[int] = None  # Milliseconds when the history request started
    quote_time: Optional[int] = None     # Milliseconds from Yahoo's quote, when available
    quote_open: Optional[float] = None
    quote_high: Optional[float] = None
    quote_low: Optional[float] = None

class HistoricalDataPoint(BaseModel):
    date: str
    open: float
    high: float
    low: float
    close: float
    volume: float
    rsi: Optional[float] = None
    macd: Optional[float] = None
    macd_signal: Optional[float] = None
    sma20: Optional[float] = None
    sma50: Optional[float] = None
    ema12: Optional[float] = None
    ema26: Optional[float] = None
    bb_upper: Optional[float] = None
    bb_middle: Optional[float] = None
    bb_lower: Optional[float] = None
    stoch_k: Optional[float] = None
    stoch_d: Optional[float] = None
    sma200: Optional[float] = None
    # Indicators computed in data_processing.py (missing from original model)
    adx: Optional[float] = None
    cci: Optional[float] = None
    ichimoku_a: Optional[float] = None
    ichimoku_b: Optional[float] = None
    ichimoku_base_line: Optional[float] = None
    ichimoku_conversion_line: Optional[float] = None

class StockDetail(Stock):
    historical_data: List[HistoricalDataPoint]

class ImagePredictionResponse(BaseModel):
    source: str
    gemini_status: Optional[str] = None
    rationale: Optional[str] = None
    prediction: str
    entry_price: Optional[float] = None
    exit_price: Optional[float] = None
    symbol: Optional[str] = None
