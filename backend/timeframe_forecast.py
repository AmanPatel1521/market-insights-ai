"""Five-bar forecasts for the chart. The daily feed keeps its existing model."""

import math
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

from data_processing import PREDICTION_HORIZON_DAYS, STRONG_SIGNAL_PCT

HORIZON = PREDICTION_HORIZON_DAYS
MIN_BARS = 60
LOOKBACK = 500
MIN_MOVE_PCT = {
    "1m": 0.05, "5m": 0.10, "15m": 0.15, "30m": 0.20, "1h": 0.25,
    "1wk": 1.25, "1mo": 2.0,
}


def closed_bars(frame, symbol, interval, now=None):
    """A provider timestamp is the open of a bar, not its completion time."""
    last = frame.index[-1]
    now = pd.Timestamp.now(tz=last.tz) if now is None else now
    if interval == "1mo":
        end = last.normalize() + pd.offsets.MonthBegin()
    elif interval == "1wk":
        end = last.normalize() + pd.DateOffset(weeks=1)
    else:
        end = last + pd.Timedelta(interval)
        if symbol.endswith(".NS"):
            end = min(end, last.normalize() + pd.Timedelta(hours=15, minutes=30))
    return frame if now >= end else frame.iloc[:-1]


def timeframe_forecast(history: pd.DataFrame, interval: str):
    """Fit to the selected symbol and bar size, using only matured labels."""
    if len(history) < MIN_BARS:
        return None
    frame = history.tail(LOOKBACK)
    values = frame[["Open", "High", "Low", "Close"]].to_numpy(dtype=float)
    if not np.isfinite(values).all() or (values <= 0).any():
        return None
    opening, high, low, close = np.log(values).T
    # Each feature uses bars ending at the origin. Scale the features and
    # outcomes in units of a typical five-bar move to limit shock sensitivity.
    returns = close[HORIZON:] - close[:-HORIZON]
    scale = np.median(np.abs(returns)) / 0.67449
    if scale < 1e-8:
        return None
    indices = np.arange(20, len(close))
    moves = [(close[indices] - close[indices - lag]) * math.sqrt(HORIZON / lag)
             for lag in (1, 3, 5, 10, 20)]
    body = close[indices] - opening[indices]
    position = 2 * close[indices] - high[indices] - low[indices]
    features = np.column_stack([*moves, body, position])
    features = np.clip(features / scale, -3, 3)
    # A label starting at i is known only after i + HORIZON. Never fit
    # on the final five feature rows, even in the historical evaluation.
    train = features[:-HORIZON]
    labels = np.clip(returns[20:] / scale, -3, 3)
    model = Ridge(alpha=0.35 * len(train), fit_intercept=False)
    model.fit(train, labels)
    estimate = float(model.predict(features[-1:])[0]) + 0.25 * float(np.median(labels))
    move = math.expm1(float(np.clip(estimate, -1.5, 1.5)) * scale) * 100
    threshold = max(MIN_MOVE_PCT[interval], 0.20 * scale * 100)
    prediction = "Hold"
    if abs(move) >= threshold:
        prediction = "Buy" if move > 0 else "Sell"
        if abs(move) >= max(STRONG_SIGNAL_PCT, 3 * threshold):
            prediction = "Strong " + prediction
    price = float(frame["Close"].iloc[-1])
    origin = frame.index[-1]
    return {
        "interval": interval, "horizon": HORIZON,
        "origin": origin.strftime("%Y-%m-%d") if interval in ("1wk", "1mo") else origin.isoformat(),
        "price": price, "predicted_price": price * (1 + move / 100),
        "prediction": prediction, "threshold_pct": threshold,
    }
