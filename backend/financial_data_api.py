import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta, timezone
from database import get_db_connection
from psycopg2.extras import execute_values
from data_processing import process_stock_data
import traceback

DB_COLUMNS = [
    'Date', 'Open', 'High', 'Low', 'Close', 'Volume', 'RSI', 'MACD', 'MACD_Signal',
    'SMA20', 'SMA50', 'EMA12', 'EMA26', 'BB_upper', 'BB_middle', 'BB_lower',
    'STOCH_K', 'STOCH_D', 'SMA200'
]

def get_processed_stock_from_db(symbol: str):
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("""
            SELECT s.name, s.prediction, s.predicted_price, s.predicted_date, sp.*
            FROM stocks s
            JOIN stock_prices sp ON s.id = sp.stock_id
            WHERE s.symbol = %s AND s.last_updated >= %s
            ORDER BY sp.date DESC
        """, (symbol, datetime.utcnow() - timedelta(days=1)))
        
        rows = cur.fetchall()
        if rows:
            print(f"INFO: Found {len(rows)} rows for {symbol} in the database.")
            
            # Dynamically get column names from cursor description
            colnames = [desc[0] for desc in cur.description]
            
            # Create a DataFrame from the fetched rows and column names
            df = pd.DataFrame(rows, columns=colnames)
            
            # Convert column names to a consistent format (e.g., capitalize)
            df.columns = [col.capitalize() for col in df.columns]
            
            # Rename columns to match the expected format
            df = df.rename(columns={
                'Date': 'Date',
                'Open_price': 'Open',
                'High_price': 'High',
                'Low_price': 'Low',
                'Close_price': 'Close',
                'Volume': 'Volume'
            })
            
            # Ensure 'Date' column is in datetime format and set it as the index
            df['Date'] = pd.to_datetime(df['Date'])
            df = df.set_index('Date')
            
            # Extract additional data from the first row
            name = df['Name'].iloc[0]
            prediction = df['Prediction'].iloc[0]
            predicted_price = df['Predicted_price'].iloc[0]
            predicted_date = df['Predicted_date'].iloc[0]
            
            # Select only the required columns for the final DataFrame
            df = df[['Open', 'High', 'Low', 'Close', 'Volume']]
            
            return name, df, prediction, predicted_price, predicted_date

    except Exception as e:
        print(f"ERROR: Error fetching processed data for {symbol} from DB: {e}")
    finally:
        cur.close()
        conn.close()
        
    return None, None, None, None, None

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


async def get_multiple_daily_prices(symbols_map: dict[str, str], min_price: float = None, max_price: float = None):
    all_data = {}
    symbols_to_fetch_live = []

    # First, try to get data from the database
    for symbol in symbols_map.keys():
        name, df, prediction, predicted_price, predicted_date = get_processed_stock_from_db(symbol)
        if df is not None:
            all_data[symbol] = (df, prediction, predicted_price, predicted_date)
            print(f"INFO: Found fresh data for {symbol} in the database.")
        else:
            symbols_to_fetch_live.append(symbol)

    if symbols_to_fetch_live:
        print(f"INFO: Batch fetching {len(symbols_to_fetch_live)} symbols from yfinance API.")
        live_hist = None
        try:
            live_hist = yf.download(symbols_to_fetch_live, period="2y", group_by='ticker', auto_adjust=False)
        except Exception as e:
            print(f"ERROR: yfinance download failed: {e}")
            print(traceback.format_exc())

        if live_hist is not None and not live_hist.empty:
            for symbol in symbols_to_fetch_live:
                print(f"INFO: Processing symbol: {symbol}")
                try:
                    if len(symbols_to_fetch_live) > 1:
                        hist = live_hist[symbol]
                    else:
                        hist = live_hist
                    
                    if hist.empty:
                        print(f"WARNING: yfinance returned no data for {symbol}. History is empty.")
                        continue
                    if 'Close' not in hist.columns:
                        print(f"WARNING: 'Close' column not found for symbol {symbol}. Available columns: {hist.columns.tolist()}")
                        continue
                    if hist['Close'].isnull().all():
                        print(f"WARNING: yfinance returned no data for {symbol}. All 'Close' prices are null.")
                        continue

                    name = symbols_map.get(symbol, symbol.split('.')[0])

                    processed_data = process_stock_data(hist, predict_price_enabled=True)
                    if processed_data is None:
                        print(f"ERROR: Failed to process data for {symbol} after batch fetch.")
                        continue

                    df, prediction, predicted_price, predicted_date = processed_data
                    save_processed_stock_to_db(symbol, name, df, prediction, predicted_price, predicted_date)
                    all_data[symbol] = (df, prediction, predicted_price, predicted_date)
                    print(f"INFO: Successfully processed symbol: {symbol}")

                except Exception as e:
                    print(f"ERROR: Error processing {symbol} from batch data: {e}")
                    print(traceback.format_exc())

    filtered_data = {}
    for symbol, data_tuple in all_data.items():
        df, prediction, predicted_price, predicted_date = data_tuple
        if (min_price is None or df['Close'].iloc[-1] >= min_price) and \
           (max_price is None or df['Close'].iloc[-1] <= max_price):
            filtered_data[symbol] = Stock(
                symbol=symbol,
                name=symbols_map.get(symbol, symbol.split('.')[0]),
                price=df['Close'].iloc[-1],
                change=df['Close'].iloc[-1] - df['Close'].iloc[-2],
                prediction=prediction,
                predicted_price=predicted_price,
                predicted_date=predicted_date,
            )
        else:
            print(f"INFO: Skipping {symbol} as its price ({df['Close'].iloc[-1]}) is outside the filter range.")
            
    return filtered_data



