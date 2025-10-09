import yfinance as yf
import pandas as pd
import traceback
from typing import Dict

from data_processing import process_stock_data
from models import Stock

async def get_multiple_daily_prices(symbols_map: dict[str, str]) -> Dict[str, Stock]:
    """
    Fetches live data for all symbols, processes it, and returns a map of Stock objects.
    This function is for populating the in-memory cache.
    """
    print(f"INFO: Batch fetching {len(symbols_map)} symbols from yfinance API for cache update.")
    all_stocks_map = {}
    
    symbols_list = list(symbols_map.keys())
    try:
        live_hist_data = yf.download(symbols_list, period="2y", group_by='ticker', auto_adjust=False)
        if live_hist_data.empty:
            print("ERROR: yfinance download returned no data for all symbols.")
            return {}

        for symbol, name in symbols_map.items():
            try:
                # For single stock download, yfinance returns a DataFrame, not a dict of DataFrames
                hist = live_hist_data[symbol] if len(symbols_list) > 1 else live_hist_data
                
                if hist.empty or 'Close' not in hist.columns or hist['Close'].isnull().all():
                    print(f"WARNING: No valid data for {symbol} in yfinance batch response.")
                    continue

                processed_data = process_stock_data(hist, predict_price_enabled=True)
                if processed_data is None:
                    print(f"ERROR: Failed to process data for {symbol}.")
                    continue

                df, prediction, predicted_price, predicted_date = processed_data
                
                all_stocks_map[symbol] = Stock(
                    symbol=symbol,
                    name=name,
                    price=df['Close'].iloc[-1],
                    change=df['Close'].iloc[-1] - df['Close'].iloc[-2] if len(df) > 1 else 0,
                    prediction=prediction,
                    predicted_price=predicted_price,
                    predicted_date=predicted_date,
                )
            except Exception as e:
                print(f"ERROR: Error processing {symbol} from batch data: {e}")
                # print(traceback.format_exc())

        return all_stocks_map

    except Exception as e:
        print(f"ERROR: yfinance download failed for batch update: {e}")
        # print(traceback.format_exc())
        return {}

async def get_live_stock_detail_data(symbol: str) -> pd.DataFrame | None:
    """
    Fetches and processes live historical data for a single stock symbol.
    """
    print(f"INFO: Fetching live historical data for {symbol}")
    try:
        hist = yf.download([symbol], period="2y", auto_adjust=False)
        if hist.empty:
            return None

        # process_stock_data returns: df, prediction, predicted_price, predicted_date
        processed_data = process_stock_data(hist, predict_price_enabled=False) # Prediction not needed here
        if processed_data is None:
            return None
        
        df, _, _, _ = processed_data
        return df

    except Exception as e:
        print(f"ERROR: Failed to get live detail data for {symbol}: {e}")
        return None