from pydantic import BaseModel
from typing import List, Optional

# Pydantic Models
class Stock(BaseModel):
    symbol: str
    name: str
    price: float
    change: float
    prediction: str
    predicted_price: Optional[float] = None
    predicted_date: Optional[str] = None

    def model_dump(self, **kwargs):
        data = super().model_dump(**kwargs)
        data['change'] = f"{self.change:.2f}%"
        # Ensure optional fields are present, even if None, for consistent JSON structure
        data['predicted_price'] = self.predicted_price
        data['predicted_date'] = self.predicted_date
        return data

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

class StockDetail(Stock):
    historical_data: List[HistoricalDataPoint]

class ImagePredictionResponse(BaseModel):
    prediction: str
    entry_price: Optional[float] = None
    exit_price: Optional[float] = None
    symbol: Optional[str] = None
