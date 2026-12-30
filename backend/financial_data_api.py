import yfinance as yf
import pandas as pd
import traceback
import asyncio
import time
import logging
from datetime import date
from functools import lru_cache
from io import BytesIO
from typing import Dict

import requests

from data_processing import (
    ACTIONABLE_SIGNAL_PCT, PREDICTION_HORIZON_DAYS, STRONG_SIGNAL_PCT,
    get_future_calendar_day, model_for_symbol, process_stock_data,
)
from models import Stock
from market_context import attach_context, benchmark_symbols
from news_sentiment import NewsSignal, evaluate_news_signal, fetch_verified_market_news

PREDICTION_STEPS = ["Strong Sell", "Sell", "Hold", "Buy", "Strong Buy"]


def predicted_change_pct(current_price: float, predicted_price: float | None) -> float | None:
    if predicted_price is None or current_price == 0:
        return None
    return ((predicted_price - current_price) / current_price) * 100


def signal_at_quote(prediction: str, pct_change: float | None, threshold: float = ACTIONABLE_SIGNAL_PCT) -> str:
    """A quote can reduce a signal's strength, but cannot create or reverse one."""
    if prediction == "Hold" or pct_change is None:
        return "Hold"
    remaining = pct_change if prediction.endswith("Buy") else -pct_change
    if remaining < threshold:
        return "Hold"
    if remaining < STRONG_SIGNAL_PCT:
        return prediction.removeprefix("Strong ")
    return prediction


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


@lru_cache(maxsize=8)
def _nse_closes(day: date, refresh_window: int) -> dict[str, float]:
    """One archive request per session per refresh window, even on failure."""
    url = f"https://archives.nseindia.com/products/content/sec_bhavdata_full_{day:%d%m%Y}.csv"
    try:
        response = requests.get(url, timeout=6)
        response.raise_for_status()
        data = pd.read_csv(BytesIO(response.content), skipinitialspace=True,
                           usecols=["SYMBOL", "SERIES", "DATE1", "CLOSE_PRICE"])
        dates = pd.to_datetime(data["DATE1"], format="%d-%b-%Y", errors="coerce")
        equities = data.loc[(data["SERIES"] == "EQ") & (dates == pd.Timestamp(day))]
        equities = equities.drop_duplicates("SYMBOL", keep=False).set_index("SYMBOL")
        prices = pd.to_numeric(equities["CLOSE_PRICE"], errors="coerce")
        return prices[prices > 0].to_dict()
    except (requests.RequestException, ValueError, KeyError) as exc:
        logging.getLogger(__name__).warning("NSE closing file unavailable for %s: %s", day, exc)
        return {}


def complete_latest_bar(symbol: str, history: pd.DataFrame) -> pd.DataFrame:
    """Repair only a missing final close, never historical gaps or complete bars."""
    if not symbol.endswith(".NS") or history.empty:
        return history
    # Batch downloads may include extra dates belonging to other exchanges.
    bars = history.dropna(how="all")
    if bars.empty:
        return history
    row = bars.iloc[-1]
    if pd.notna(row.get("Close")) or not all(row.get(k, 0) > 0 for k in ("Open", "High", "Low", "Volume")):
        return history
    stamp = bars.index[-1]
    closes = _nse_closes(stamp.date(), int(time.time()) // 300)
    price = closes.get(symbol.removesuffix(".NS"))
    # The daily provider stores prices as floats; NSE publishes decimal rupees.
    if price is None or not round(float(row["Low"]), 2) <= price <= round(float(row["High"]), 2):
        return history
    repaired = history.copy()
    repaired.loc[stamp, "Close"] = price
    return repaired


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

        snapshot_time = int(time.time() * 1000)
        indices = benchmark_symbols(symbols_list)
        requested = symbols_list + indices
        live_hist_data = await asyncio.to_thread(
            yf.download,
            requested,
            period="2y",
            group_by='ticker',
            auto_adjust=False,
            progress=False,
        )
        if live_hist_data.empty:
            print("ERROR: yfinance download returned no data for all symbols.")
            return {}

        benchmarks = pd.DataFrame({
            index: extract_symbol_history(live_hist_data, index, len(requested)).get("Close")
            for index in indices
        }, index=live_hist_data.index)
        for symbol, name in symbols_map.items():
            try:
                hist = extract_symbol_history(live_hist_data, symbol, len(requested))
                if hist.empty or 'Close' not in hist.columns or hist['Close'].isnull().all():
                    print(f"WARNING: No valid data for {symbol} in yfinance batch response.")
                    continue

                hist = await asyncio.to_thread(complete_latest_bar, symbol, hist)
                hist = attach_context(hist, symbol, benchmarks)
                # Keep feature computation and training off the event loop.
                processed_data = await asyncio.to_thread(
                    process_stock_data, hist, model=model_for_symbol(symbol)
                )
                if processed_data is None:
                    print(f"ERROR: Failed to process data for {symbol}.")
                    continue

                df, prediction, predicted_price, predicted_date = processed_data
                if predicted_date and symbol.endswith("-USD"):
                    predicted_date = get_future_calendar_day(df.index[-1], PREDICTION_HORIZON_DAYS).strftime("%Y-%m-%d")
                current_price = df['Close'].iloc[-1]
                pct_change = predicted_change_pct(current_price, predicted_price)
                news_signal = evaluate_news_signal(symbol, name, news_items)
                prediction = apply_news_confirmation(prediction, pct_change, news_signal)
                extra = df.attrs.get("experimental_signal")
                if extra and (prediction != "Hold" or apply_news_confirmation(extra, pct_change, news_signal) != extra):
                    extra = None
                
                all_stocks_map[symbol] = Stock(
                    symbol=symbol,
                    name=name,
                    price=current_price,
                    price_date=df.index[-1].strftime("%Y-%m-%d"),
                    snapshot_time=snapshot_time,
                    change=df['Close'].iloc[-1] - df['Close'].iloc[-2] if len(df) > 1 else 0,
                    prediction=prediction,
                    experimental_signal=extra,
                    experimental_cutoff=df.attrs.get("experimental_cutoff") if extra else None,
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

CHART_PERIODS = {
    "1m": "5d", "5m": "1mo", "15m": "1mo", "30m": "1mo", "1h": "3mo",
    "1d": "2y", "1wk": "5y", "1mo": "10y",
}


def chart_history(symbol: str, interval: str) -> pd.DataFrame | None:
    # Ticker.history retains the exchange timezone, unlike grouped downloads.
    # Yahoo's 30m resampling uses the clock hour, not the NSE 09:15 open.
    nse_half_hour = interval == "30m" and symbol.endswith(".NS")
    period = "7d" if symbol == "GC=F" and interval == "1m" else CHART_PERIODS[interval]
    frame = yf.Ticker(symbol).history(
        period=period, interval="15m" if nse_half_hour else interval,
        auto_adjust=False, actions=False, timeout=12,
    )
    if frame.empty:
        return None
    frame = frame[~frame.index.duplicated(keep="last")].sort_index()
    if interval == "1d":
        frame = complete_latest_bar(symbol, frame)
    if nse_half_hour:
        frame = frame.resample("30min", origin="start_day", offset="15min").agg({
            "Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum",
        })
    frame = frame.dropna(subset=["Open", "High", "Low", "Close"]).tail(2300).copy()
    if frame.empty:
        return None
    frame["Volume"] = frame["Volume"].fillna(0)
    # New listings can have too few bars for long-window studies.
    if len(frame) < 50:
        return frame
    processed = process_stock_data(frame, predict_price_enabled=False)
    # Keep 300 warm-up bars for the indicators outside the response.
    return processed[0].tail(2000) if processed is not None else None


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

        hist = await asyncio.to_thread(complete_latest_bar, symbol, hist)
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
