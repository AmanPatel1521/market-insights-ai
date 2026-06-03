import pandas as pd
import ta
from typing import Tuple, Optional

from sklearn.ensemble import RandomForestRegressor
import holidays

STRONG_SIGNAL_PCT = 3.0
ACTIONABLE_SIGNAL_PCT = 1.25
TECHNICAL_STRONG_CONFIRMATION = 1.5

def get_next_business_day(date):
    # Using national IN holiday calendar; NSE/BSE are in Mumbai (Maharashtra)
    # Overlay with exchange-specific closures if needed
    india_holidays = holidays.country_holidays('IN', subdiv='MH')  # Maharashtra
    next_day = date + pd.Timedelta(days=1)
    while next_day.weekday() >= 5 or next_day in india_holidays:
        next_day += pd.Timedelta(days=1)
    return next_day

def predict_price(df: pd.DataFrame) -> Optional[Tuple[float, str]]:
    if len(df) < 50:
        return None, None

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

    # Create target (percentage change) and drop rows with NaN features for training
    df_copy['Target'] = (df_copy['Close'].shift(-1) - df_copy['Close']) / df_copy['Close']
    df_copy.dropna(inplace=True)

    if df_copy.empty:
        return None, None

    X_train = df_copy[feature_cols]
    y_train = df_copy['Target']

    if len(X_train) == 0:
        return None, None

    model = RandomForestRegressor(n_estimators=100, random_state=42, n_jobs=-1)
    model.fit(X_train, y_train)

    # Handle potential NaNs in the features for the day we want to predict
    if last_day_features_df.isnull().values.any():
        last_day_features_df.ffill(inplace=True)
        last_day_features_df.bfill(inplace=True)

    if last_day_features_df.isnull().values.any():
        return None, None

    predicted_pct_change = model.predict(last_day_features_df)[0]
    predicted_price = df['Close'].iloc[-1] * (1 + predicted_pct_change)
    predicted_date = get_next_business_day(df.index[-1])

    return float(predicted_price), predicted_date.strftime("%Y-%m-%d")

def process_stock_data(df: pd.DataFrame, predict_price_enabled: bool = True) -> Optional[Tuple[pd.DataFrame, str, Optional[float], Optional[str]]]:
    df = df.copy()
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
        predicted_price, predicted_date = predict_price(df)

        # Adjust prediction based on predicted percentage move, not rupee value.
        # A high-priced stock moving ₹1 is noise; a low-priced stock moving the
        # same rupee amount can still be meaningful if the percentage is large.
        if predicted_price is None or latest_close is None or latest_close == 0:
            prediction = "Hold"
        else:
            price_change_percentage = ((predicted_price - latest_close) / latest_close) * 100
            if price_change_percentage >= STRONG_SIGNAL_PCT and score >= TECHNICAL_STRONG_CONFIRMATION:
                prediction = "Strong Buy"
            elif price_change_percentage >= ACTIONABLE_SIGNAL_PCT and score >= 0:
                prediction = "Buy"
            elif price_change_percentage <= -STRONG_SIGNAL_PCT and score <= -TECHNICAL_STRONG_CONFIRMATION:
                prediction = "Strong Sell"
            elif price_change_percentage <= -ACTIONABLE_SIGNAL_PCT and score <= 0:
                prediction = "Sell"
            else:
                prediction = "Hold"
    else:
        predicted_price, predicted_date = None, None

    df["predicted_price"] = predicted_price
    df["predicted_date"] = predicted_date

    return df, prediction, predicted_price, predicted_date
