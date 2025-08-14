import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta, timezone
from database import get_db_connection
from psycopg2.extras import execute_values
from data_processing import process_stock_data

DB_COLUMNS = [
    'Date', 'Open', 'High', 'Low', 'Close', 'Volume', 'RSI', 'MACD', 'MACD_Signal',
    'SMA20', 'SMA50', 'EMA12', 'EMA26', 'BB_upper', 'BB_middle', 'BB_lower',
    'STOCH_K', 'STOCH_D', 'SMA200'
]

def get_processed_stock_from_db(symbol: str):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT id, last_updated, prediction, predicted_price, predicted_date 
        FROM stocks WHERE symbol = %s
    """, (symbol,))
    stock_record = cur.fetchone()

    if stock_record:
        stock_id, last_updated, prediction, predicted_price, predicted_date = stock_record
        if last_updated and last_updated > datetime.now(timezone.utc) - timedelta(days=1):
            query_cols = ", ".join([f"{col.lower()}_price" if col in ['Open', 'High', 'Low', 'Close'] else col.lower() for col in DB_COLUMNS[1:]])
            cur.execute(f"SELECT date, {query_cols} FROM stock_prices WHERE stock_id = %s ORDER BY date", (stock_id,))
            price_records = cur.fetchall()
            if price_records:
                df = pd.DataFrame(price_records, columns=DB_COLUMNS)
                df['Date'] = pd.to_datetime(df['Date'])
                df.set_index('Date', inplace=True)
                cur.close()
                conn.close()
                print(f"SUCCESS: Found fresh cached data for {symbol}")
                return df, prediction, predicted_price, predicted_date.strftime('%Y-%m-%d') if predicted_date else None

    cur.close()
    conn.close()
    print(f"INFO: No fresh cached data for {symbol}, will fetch and process.")
    return None, None, None, None

def save_processed_stock_to_db(symbol: str, name: str, df: pd.DataFrame, prediction: str, predicted_price: float, predicted_date: str):
    conn = get_db_connection()
    cur = conn.cursor()
    now_utc = datetime.now(timezone.utc)
    try:
        cur.execute("""
            INSERT INTO stocks (symbol, name, last_updated, prediction, predicted_price, predicted_date)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (symbol) DO UPDATE SET 
                name = EXCLUDED.name,
                last_updated = EXCLUDED.last_updated,
                prediction = EXCLUDED.prediction,
                predicted_price = EXCLUDED.predicted_price,
                predicted_date = EXCLUDED.predicted_date
            RETURNING id;
        """, (symbol, name, now_utc, prediction, predicted_price, predicted_date))
        stock_id = cur.fetchone()[0]

        cur.execute("DELETE FROM stock_prices WHERE stock_id = %s", (stock_id,))
        df_to_save = df.reset_index()
        args_list = []
        for _, row in df_to_save.iterrows():
            args = [stock_id, row.get('Date').date()] + [row.get(col) for col in DB_COLUMNS[1:]]
            args_list.append(tuple(args))

        if args_list:
            insert_cols = ", ".join([f"{col.lower()}_price" if col in ['Open', 'High', 'Low', 'Close'] else col.lower() for col in DB_COLUMNS[1:]])
            execute_values(cur, f"INSERT INTO stock_prices (stock_id, date, {insert_cols}) VALUES %s", args_list)

        conn.commit()
        print(f"SUCCESS: Saved processed data for {symbol} to database.")
    except Exception as e:
        conn.rollback()
        print(f"ERROR: Error saving processed data for {symbol}: {e}")
    finally:
        cur.close()
        conn.close()

def get_daily_prices_and_process(symbol: str, name: str = None, predict_price_enabled: bool = True):
    if name is None:
        name = symbol.split('.')[0]

    df, prediction, predicted_price, predicted_date = get_processed_stock_from_db(symbol)
    if df is not None:
        return df, prediction, predicted_price, predicted_date

    print(f"INFO: Fetching {symbol} from yfinance API.")
    try:
        ticker = yf.Ticker(symbol)
        hist = ticker.history(period="2y")
        if hist.empty:
            print(f"WARNING: yfinance returned no data for {symbol}.")
            return pd.DataFrame(), None, None, None

        processed_data = process_stock_data(hist, predict_price_enabled=predict_price_enabled)
        if processed_data is None:
            print(f"ERROR: Failed to process data for {symbol}")
            return pd.DataFrame(), None, None, None

        df, prediction, predicted_price, predicted_date = processed_data
        save_processed_stock_to_db(symbol, name, df, prediction, predicted_price, predicted_date)
        return df, prediction, predicted_price, predicted_date

    except Exception as e:
        print(f"ERROR: Failed to fetch/process data for {symbol}: {e}")
        return pd.DataFrame(), None, None, None

def get_multiple_daily_prices(symbols_map: dict[str, str], min_price: float = None, max_price: float = None):
    all_data = {}
    for symbol, name in symbols_map.items():
        try:
            df, prediction, predicted_price, predicted_date = get_processed_stock_from_db(symbol)
            if df is not None:
                if (min_price is not None and predicted_price < min_price) or \
                   (max_price is not None and predicted_price > max_price):
                    print(f"INFO: Skipping {symbol} as its predicted price ({predicted_price}) is outside the filter range.")
                    continue
                all_data[symbol] = (df, prediction, predicted_price, predicted_date)
            else:
                df, prediction, predicted_price, predicted_date = get_daily_prices_and_process(symbol, name)
                if df.empty:
                    print(f"WARNING: No data returned for {symbol}.")
                    continue
                if (min_price is not None and predicted_price < min_price) or \
                   (max_price is not None and predicted_price > max_price):
                    print(f"INFO: Skipping {symbol} as its predicted price ({predicted_price}) is outside the filter range.")
                    continue
                all_data[symbol] = (df, prediction, predicted_price, predicted_date)
        except Exception as e:
            print(f"ERROR: Unhandled error processing {symbol}: {e}")
    return all_data