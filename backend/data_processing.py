import pandas as pd
import ta
from typing import Literal, Tuple, Optional

from sklearn.ensemble import RandomForestRegressor
import holidays

STRONG_SIGNAL_PCT = 3.0
ACTIONABLE_SIGNAL_PCT = 1.25
TECHNICAL_STRONG_CONFIRMATION = 1.0
PREDICTION_HORIZON_DAYS = 5
PriceModel = Literal["blend", "swing", "forest", "calibrated"]
NSE_MODEL: PriceModel = "blend"


def model_for_symbol(symbol: str) -> PriceModel:
    return NSE_MODEL if symbol.endswith(".NS") else "forest"


def get_future_business_day(date, days: int = 1):
    # Using national IN holiday calendar; NSE/BSE are in Mumbai (Maharashtra)
    # Overlay with exchange-specific closures if needed
    india_holidays = holidays.country_holidays('IN', subdiv='MH')  # Maharashtra
    next_day = date
    days_added = 0
    while days_added < days:
        next_day += pd.Timedelta(days=1)
        if next_day.weekday() >= 5 or next_day in india_holidays:
            continue
        days_added += 1
    return next_day

def get_next_business_day(date):
    return get_future_business_day(date, 1)

def get_next_calendar_day(date):
    return date + pd.Timedelta(days=1)

def get_future_calendar_day(date, days: int = 1):
    next_day = date
    for _ in range(days):
        next_day = get_next_calendar_day(next_day)
    return next_day

def calibrated_return(close: pd.Series, forest_return: float) -> float:
    # Balance the high-variance forest with the typical five-bar return and
    # a partial reversal of the last day's move. Only completed returns enter.
    typical = close.pct_change(PREDICTION_HORIZON_DAYS, fill_method=None).median()
    last_move = close.iloc[-1] / close.iloc[-2] - 1
    return float(0.25 * forest_return + 0.25 * typical - 0.20 * last_move)


def swing_return(close: pd.Series) -> float:
    """Original five-session NSE estimate, retained for paired backtests."""
    typical = close.pct_change(PREDICTION_HORIZON_DAYS, fill_method=None).median()
    move = close.iloc[-1] / close.iloc[-11] - 1
    # Small moves provided little directional information in development.
    # Shrink the typical return and allow a partial, asymmetric reversal.
    downside = max(0.0, -move - 0.02)
    upside = max(0.0, move - 0.02)
    return float(0.4 * typical + 0.15 * downside - 0.05 * upside)


def blended_return(close: pd.Series, opening: pd.Series) -> float:
    """Estimate a five-session return from historical drift and recent pressure."""
    returns = close.pct_change(PREDICTION_HORIZON_DAYS, fill_method=None)
    drift = 0.10 * (returns.median() + returns.tail(200).median())

    # Average two measures of the move to limit the influence of overnight gaps.
    n = PREDICTION_HORIZON_DAYS
    intraday = (close.tail(n) / opening.tail(n) - 1).sum()
    recent = close.iloc[-1] / close.iloc[-4] - 1
    pressure = (intraday + recent) / 2
    reversal = max(0.0, -pressure - 0.04) - max(0.0, pressure - 0.07)

    # A sustained move is weaker evidence for a bounce than a sudden shock.
    prior_week = close.iloc[-4] / close.iloc[-11] - 1
    if (reversal > 0 and prior_week < -0.04) or (reversal < 0 and prior_week > 0.04):
        reversal *= 0.25
    estimate = drift + 0.25 * reversal
    return float(max(-0.05, min(0.05, estimate)))


def signal_threshold(df: pd.DataFrame) -> float:
    """Optional threshold only for aligned stock momentum in a quiet market."""
    if len(df) < 51 or "benchmark_move" not in df:
        return ACTIONABLE_SIGNAL_PCT
    benchmark = df["benchmark_move"].iloc[-1]
    if pd.isna(benchmark) or abs(benchmark) > 0.02:
        return ACTIONABLE_SIGNAL_PCT
    close = df["Close"]
    intraday = (close.tail(5) / df["Open"].tail(5) - 1).sum()
    recent = close.iloc[-1] / close.iloc[-4] - 1
    if intraday * recent <= 0:
        return ACTIONABLE_SIGNAL_PCT
    daily_pct = close.tail(51).pct_change(fill_method=None).std() * 100
    return float(min(ACTIONABLE_SIGNAL_PCT, max(1.0, daily_pct / 3)))


def predict_price(df: pd.DataFrame, *, model: PriceModel = NSE_MODEL) -> Tuple[Optional[float], Optional[str]]:
    # Match the historical forest's minimum required for SMA200 plus the target.
    if len(df) < 200 + PREDICTION_HORIZON_DAYS:
        return None, None

    if model in ("swing", "blend"):
        if model == "blend":
            if "Open" not in df or not (df["Open"].tail(PREDICTION_HORIZON_DAYS) > 0).all():
                return None, None
            forecast = blended_return(df["Close"], df["Open"])
        else:
            forecast = swing_return(df["Close"])
        predicted_price = df["Close"].iloc[-1] * (1 + forecast)
        predicted_date = get_future_business_day(df.index[-1], PREDICTION_HORIZON_DAYS)
        return float(predicted_price), predicted_date.strftime("%Y-%m-%d")

    df_copy = df.copy()

    feature_cols = [
        'Open', 'High', 'Low', 'Close', 'Volume', 'RSI', 'MACD', 'MACD_Signal',
        'SMA20', 'SMA50', 'EMA12', 'EMA26', 'BB_upper', 'BB_middle', 'BB_lower',
        'STOCH_K', 'STOCH_D', 'SMA200', 'ATR', 'OBV', 'price_change_1d', 'price_change_5d',
        'price_change_10d', 'price_change_20d', 'sma20_diff', 'macd_diff'
    ]

    for col in feature_cols:
        if col not in df_copy.columns:
            return None, None

    # The last row will have NaN for the target, but we need its features for prediction
    last_day_features_df = df_copy[feature_cols].iloc[-1:].copy()

    # Create a short swing target instead of a next-day blip. A one-day target
    # usually produces tiny percentage moves, which makes every symbol look Hold
    # after meaningful signal thresholds are applied.
    df_copy['Target'] = (
        df_copy['Close'].shift(-PREDICTION_HORIZON_DAYS) - df_copy['Close']
    ) / df_copy['Close']
    df_copy.dropna(inplace=True)

    if df_copy.empty:
        return None, None

    X_train = df_copy[feature_cols]
    y_train = df_copy['Target']

    if len(X_train) == 0:
        return None, None

    forest = RandomForestRegressor(n_estimators=100, random_state=42, n_jobs=-1)
    forest.fit(X_train, y_train)

    # Handle potential NaNs in the features for the day we want to predict
    if last_day_features_df.isnull().values.any():
        last_day_features_df.ffill(inplace=True)
        last_day_features_df.bfill(inplace=True)

    if last_day_features_df.isnull().values.any():
        return None, None

    predicted_pct_change = forest.predict(last_day_features_df)[0]
    if model == "calibrated":
        predicted_pct_change = calibrated_return(df["Close"], predicted_pct_change)
    predicted_price = df['Close'].iloc[-1] * (1 + predicted_pct_change)
    predicted_date = get_future_business_day(df.index[-1], PREDICTION_HORIZON_DAYS)

    return float(predicted_price), predicted_date.strftime("%Y-%m-%d")

def process_stock_data(df: pd.DataFrame, predict_price_enabled: bool = True, *, model: PriceModel = NSE_MODEL) -> Optional[Tuple[pd.DataFrame, str, Optional[float], Optional[str]]]:
    df = df.copy()
    required_price_cols = ["Open", "High", "Low", "Close", "Volume"]
    if any(col not in df.columns for col in required_price_cols):
        return None

    df[required_price_cols] = df[required_price_cols].apply(pd.to_numeric, errors="coerce")
    df = df.dropna(subset=required_price_cols)
    df = df.loc[(df[["Open", "High", "Low", "Close"]] > 0).all(axis=1)]

    if df.empty or len(df) < 50:
        return None

    try:
        high = df["High"].astype(float)
        low = df["Low"].astype(float)
        close = df["Close"].astype(float)
    except (KeyError, ValueError):
        return None

    # Calculate technical indicators
    df["RSI"] = ta.momentum.rsi(close, window=14)
    df["MACD"] = ta.trend.macd(close)
    df["MACD_Signal"] = ta.trend.macd_signal(close)
    df["SMA20"] = ta.trend.sma_indicator(close, window=20)
    df["SMA50"] = ta.trend.sma_indicator(close, window=50)
    df["EMA12"] = ta.trend.ema_indicator(close, window=12)
    df["EMA26"] = ta.trend.ema_indicator(close, window=26)
    bollinger = ta.volatility.BollingerBands(close=close, window=20, window_dev=2)
    df["BB_upper"] = bollinger.bollinger_hband()
    df["BB_middle"] = bollinger.bollinger_mavg()
    df["BB_lower"] = bollinger.bollinger_lband()
    stoch_oscillator = ta.momentum.StochasticOscillator(high=high, low=low, close=close, window=14, smooth_window=3)
    df["STOCH_K"] = stoch_oscillator.stoch()
    df["STOCH_D"] = stoch_oscillator.stoch_signal()
    df["SMA200"] = ta.trend.sma_indicator(close, window=200)
    df["ATR"] = ta.volatility.average_true_range(high, low, close, window=14)
    df["OBV"] = ta.volume.on_balance_volume(close, df["Volume"].astype(float))
    df["ADX"] = ta.trend.adx(high, low, close, window=14)
    df["CCI"] = ta.trend.cci(high, low, close, window=20)
    ichimoku = ta.trend.IchimokuIndicator(high=high, low=low, window1=9, window2=26, window3=52)
    df['ichimoku_a'] = ichimoku.ichimoku_a()
    df['ichimoku_b'] = ichimoku.ichimoku_b()
    df['ichimoku_base_line'] = ichimoku.ichimoku_base_line()
    df['ichimoku_conversion_line'] = ichimoku.ichimoku_conversion_line()

    # Feature Engineering
    df.loc[:, 'price_change_1d'] = df['Close'].pct_change(1, fill_method=None)
    df.loc[:, 'price_change_5d'] = df['Close'].pct_change(5, fill_method=None)
    df.loc[:, 'price_change_10d'] = df['Close'].pct_change(10, fill_method=None)
    df.loc[:, 'price_change_20d'] = df['Close'].pct_change(20, fill_method=None)
    df['sma20_diff'] = (df['Close'] - df['SMA20']) / df['SMA20']
    df['macd_diff'] = df['MACD'] - df['MACD_Signal']

    # Get latest values
    latest_close = close.iloc[-1]
    latest_rsi = df["RSI"].iloc[-1]
    latest_macd = df["MACD"].iloc[-1]
    latest_macd_signal = df["MACD_Signal"].iloc[-1]
    latest_sma50 = df["SMA50"].iloc[-1]
    latest_sma200 = df["SMA200"].iloc[-1]
    latest_stoch_k = df["STOCH_K"].iloc[-1]
    latest_stoch_d = df["STOCH_D"].iloc[-1]
    latest_bb_upper = df["BB_upper"].iloc[-1]
    latest_bb_lower = df["BB_lower"].iloc[-1]

    # Scoring logic
    score = 0
    if latest_rsi is not None:
        if latest_rsi < 30:
            score += 2
        elif latest_rsi > 70:
            score -= 2
        elif latest_rsi < 40:
            score += 1
        elif latest_rsi > 60:
            score -= 1

    if latest_macd is not None and latest_macd_signal is not None:
        if latest_macd > latest_macd_signal and df["MACD"].iloc[-2] < df["MACD_Signal"].iloc[-2]:
            score += 2
        elif latest_macd < latest_macd_signal and df["MACD"].iloc[-2] > df["MACD_Signal"].iloc[-2]:
            score -= 2

    if latest_sma50 is not None and latest_sma200 is not None:
        if latest_sma50 > latest_sma200 and df["SMA50"].iloc[-2] < df["SMA200"].iloc[-2]:
            score += 3
        elif latest_sma50 < latest_sma200 and df["SMA50"].iloc[-2] > df["SMA200"].iloc[-2]:
            score -= 3

    if latest_stoch_k is not None and latest_stoch_d is not None:
        if latest_stoch_k < 20 and latest_stoch_d < 20 and latest_stoch_k > latest_stoch_d:
            score += 2
        elif latest_stoch_k > 80 and latest_stoch_d > 80 and latest_stoch_k < latest_stoch_d:
            score -= 2

    if latest_close is not None and latest_bb_upper is not None and latest_bb_lower is not None:
        if latest_close < latest_bb_lower:
            score += 1.5
        elif latest_close > latest_bb_upper:
            score -= 1.5

    if df["OBV"].iloc[-1] > df["OBV"].iloc[-2]:
        score += 1.5
    else:
        score -= 1.5

    # Technical-only fallback. Price model output below can override this, but
    # these wider bands avoid strong labels when indicators are merely mixed.
    if score >= 5:
        prediction = "Strong Buy"
    elif score >= 2:
        prediction = "Buy"
    elif score > -2:
        prediction = "Hold"
    elif score > -5:
        prediction = "Sell"
    else:
        prediction = "Strong Sell"

    if predict_price_enabled:
        predicted_price, predicted_date = predict_price(df, model=model)

        # Adjust prediction based on predicted percentage move, not rupee value.
        # A high-priced stock moving ₹1 is noise; a low-priced stock moving the
        # same rupee amount can still be meaningful if the percentage is large.
        if predicted_price is None or latest_close is None or latest_close == 0:
            prediction = "Hold"
        else:
            price_change_percentage = ((predicted_price - latest_close) / latest_close) * 100
            threshold = ACTIONABLE_SIGNAL_PCT
            if price_change_percentage >= STRONG_SIGNAL_PCT and score >= TECHNICAL_STRONG_CONFIRMATION:
                prediction = "Strong Buy"
            elif price_change_percentage >= threshold and score >= -0.5:
                prediction = "Buy"
            elif price_change_percentage <= -STRONG_SIGNAL_PCT and score <= -TECHNICAL_STRONG_CONFIRMATION:
                prediction = "Strong Sell"
            elif price_change_percentage <= -threshold and score <= 0.5:
                prediction = "Sell"
            else:
                prediction = "Hold"
            # Share the same target and technical checks in both modes. Only
            # newly qualifying calls need a different label at the live quote.
            if model == NSE_MODEL and prediction == "Hold" and "benchmark_move" in df:
                cutoff = signal_threshold(df)
                if cutoff <= abs(price_change_percentage) < threshold:
                    if price_change_percentage > 0 and score >= -0.5:
                        df.attrs["experimental_signal"] = "Buy"
                    elif price_change_percentage < 0 and score <= 0.5:
                        df.attrs["experimental_signal"] = "Sell"
                    df.attrs["experimental_cutoff"] = cutoff
    else:
        predicted_price, predicted_date = None, None

    df["predicted_price"] = predicted_price
    df["predicted_date"] = predicted_date

    return df, prediction, predicted_price, predicted_date
