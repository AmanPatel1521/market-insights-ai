import yfinance as yf
import pandas as pd
import traceback
import asyncio
from typing import Dict

from data_processing import process_stock_data
from models import Stock
from news_sentiment import NewsSignal, evaluate_news_signal, fetch_verified_market_news

STRONG_SIGNAL_PCT = 3.0
ACTIONABLE_SIGNAL_PCT = 1.25

PREDICTION_STEPS = ["Strong Sell", "Sell", "Hold", "Buy", "Strong Buy"]


def predicted_change_pct(current_price: float, predicted_price: float | None) -> float | None:
    if predicted_price is None or current_price == 0:
        return None
    return ((predicted_price - current_price) / current_price) * 100


def shift_prediction(prediction: str, steps: int) -> str:
    try:
        index = PREDICTION_STEPS.index(prediction)
    except ValueError:
        return prediction
    next_index = max(0, min(len(PREDICTION_STEPS) - 1, index + steps))
    return PREDICTION_STEPS[next_index]


def apply_news_confirmation(prediction: str, pct_change: float | None, news_signal: NewsSignal) -> str:
    if news_signal.matches == 0:
        return prediction

    if news_signal.score <= -2:
        if prediction in {"Strong Buy", "Buy"}:
            return shift_prediction(prediction, -1)
        if prediction == "Hold" and pct_change is not None and pct_change <= -ACTIONABLE_SIGNAL_PCT:
            return "Sell"

    if news_signal.score >= 2:
        if prediction in {"Strong Sell", "Sell"} and (pct_change is None or pct_change >= -STRONG_SIGNAL_PCT):
            return shift_prediction(prediction, 1)
        if prediction == "Hold" and pct_change is not None and pct_change >= ACTIONABLE_SIGNAL_PCT:
            return "Buy"
        if prediction == "Buy" and pct_change is not None and pct_change >= STRONG_SIGNAL_PCT:
            return "Strong Buy"

    return prediction

def extract_symbol_history(downloaded_data: pd.DataFrame, symbol: str, symbol_count: int) -> pd.DataFrame:
    if downloaded_data.empty:
        return pd.DataFrame()

    if isinstance(downloaded_data.columns, pd.MultiIndex):
        first_level = downloaded_data.columns.get_level_values(0)
        last_level = downloaded_data.columns.get_level_values(-1)

        if symbol in first_level:
            hist = downloaded_data[symbol].copy()
        elif symbol in last_level:
            hist = downloaded_data.xs(symbol, axis=1, level=-1).copy()
        elif symbol_count == 1:
            hist = downloaded_data.copy()
            hist.columns = hist.columns.droplevel(-1)
        else:
            return pd.DataFrame()

        if isinstance(hist.columns, pd.MultiIndex):
            hist.columns = hist.columns.droplevel(-1)
        return hist

    return downloaded_data.copy()

async def get_multiple_daily_prices(symbols_map: dict[str, str]) -> Dict[str, Stock]:
    """
    Fetches live data for all symbols, processes it, and returns a map of Stock objects.
    This function is for populating the in-memory cache.
    """
    print(f"INFO: Batch fetching {len(symbols_map)} symbols from yfinance API for cache update.")
    all_stocks_map = {}
    
    symbols_list = list(symbols_map.keys())
    try:
        news_items = await asyncio.to_thread(fetch_verified_market_news)

        live_hist_data = await asyncio.to_thread(
            yf.download,
            symbols_list,
            period="2y",
            group_by='ticker',
            auto_adjust=False,
            progress=False,
        )
        if live_hist_data.empty:
            print("ERROR: yfinance download returned no data for all symbols.")
            return {}

        for symbol, name in symbols_map.items():
            try:
                hist = extract_symbol_history(live_hist_data, symbol, len(symbols_list))
                
                if hist.empty or 'Close' not in hist.columns or hist['Close'].isnull().all():
                    print(f"WARNING: No valid data for {symbol} in yfinance batch response.")
                    continue

                # Offload CPU-bound RandomForest training to a thread pool
                # so FastAPI's async event loop is not blocked
                processed_data = await asyncio.to_thread(
                    process_stock_data, hist, predict_price_enabled=True
                )
                if processed_data is None:
                    print(f"ERROR: Failed to process data for {symbol}.")
                    continue

                df, prediction, predicted_price, predicted_date = processed_data
                current_price = df['Close'].iloc[-1]
                pct_change = predicted_change_pct(current_price, predicted_price)
                news_signal = evaluate_news_signal(symbol, name, news_items)
                prediction = apply_news_confirmation(prediction, pct_change, news_signal)
                
                all_stocks_map[symbol] = Stock(
                    symbol=symbol,
                    name=name,
                    price=current_price,
                    change=df['Close'].iloc[-1] - df['Close'].iloc[-2] if len(df) > 1 else 0,
                    prediction=prediction,
                    predicted_price=predicted_price,
                    predicted_date=predicted_date,
                    predicted_change_pct=pct_change,
                    news_sentiment=news_signal.score,
                    news_matches=news_signal.matches,
                )
            except Exception as e:
                print(f"ERROR: Error processing {symbol} from batch data: {e}")

        return all_stocks_map

    except Exception as e:
        print(f"ERROR: yfinance download failed for batch update: {e}")
        return {}

async def get_live_stock_detail_data(symbol: str) -> pd.DataFrame | None:
    """
    Fetches and processes live historical data for a single stock symbol.
    Downloads as a plain string (not a list) to avoid MultiIndex shape issues
    in newer versions of yfinance.
    """
    print(f"INFO: Fetching live historical data for {symbol}")
    try:
        # Use plain string (not a list) — avoids (N,1) MultiIndex shape issue
        hist = await asyncio.to_thread(
            yf.download,
            symbol,
            period="2y",
            auto_adjust=False,
            progress=False,
        )
        if hist.empty:
            return None

        # Flatten MultiIndex columns if present (yfinance >= 0.2 may still return them)
        if isinstance(hist.columns, pd.MultiIndex):
            hist.columns = hist.columns.droplevel(1)

        # Offload CPU-bound indicator calculations to a thread pool
        processed_data = await asyncio.to_thread(
            process_stock_data, hist, predict_price_enabled=False
        )
        if processed_data is None:
            return None

        df, _, _, _ = processed_data
        return df

    except Exception as e:
        print(f"ERROR: Failed to get live detail data for {symbol}: {e}")
        traceback.print_exc()
        return None
