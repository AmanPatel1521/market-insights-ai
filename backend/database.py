import psycopg2

import os
from urllib.parse import urlparse
import math

# Replace with your actual PostgreSQL connection details
# DATABASE_URL will be provided by Render

def get_db_connection():
    """Establishes a connection to the PostgreSQL database."""
    DATABASE_URL = os.environ.get('DATABASE_URL')
    if DATABASE_URL is None:
        raise ValueError("DATABASE_URL environment variable is not set")
    
    result = urlparse(DATABASE_URL)
    schema = result.username

    conn = psycopg2.connect(
        dbname=result.path[1:],
        user=result.username,
        password=result.password,
        host=result.hostname,
        port=result.port,
        options=f'-c search_path={schema},public'
    )

    # Create the user's schema if it doesn't exist
    with conn.cursor() as cur:
        cur.execute(f"CREATE SCHEMA IF NOT EXISTS {schema};")
        conn.commit()

    return conn

def create_tables():
    """Creates the necessary tables in the database if they don't exist."""
    conn = get_db_connection()
    cur = conn.cursor()

    # Create a table for storing stock data and the final prediction
    cur.execute("""
        CREATE TABLE IF NOT EXISTS stocks (
            id SERIAL PRIMARY KEY,
            symbol VARCHAR(20) NOT NULL UNIQUE,
            name VARCHAR(100) NOT NULL,
            last_updated TIMESTAMPTZ,
            prediction VARCHAR(20),
            predicted_price REAL,
            predicted_date DATE
        );
    """)

    # Create a table for storing historical price data and calculated indicators
    cur.execute("""
        CREATE TABLE IF NOT EXISTS stock_prices (
            id SERIAL PRIMARY KEY,
            stock_id INTEGER REFERENCES stocks(id),
            date DATE NOT NULL,
            open_price REAL,
            high_price REAL,
            low_price REAL,
            close_price REAL,
            volume BIGINT,
            rsi REAL,
            macd REAL,
            macd_signal REAL,
            sma20 REAL,
            sma50 REAL,
            ema12 REAL,
            ema26 REAL,
            bb_upper REAL,
            bb_middle REAL,
            bb_lower REAL,
            stoch_k REAL,
            stoch_d REAL,
            sma200 REAL,
            UNIQUE(stock_id, date)
        );
    """)

    conn.commit()
    cur.close()
    conn.close()

def get_processed_stocks_from_db(symbol: str = None, min_price=None, max_price=None):
    """Retrieves processed stock data and their latest prices from the database."""
    conn = get_db_connection()
    cur = conn.cursor()

    query = """
        WITH latest_prices AS (
            SELECT
                stock_id,
                date,
                close_price,
                LAG(close_price, 1) OVER (PARTITION BY stock_id ORDER BY date) as prev_close_price
            FROM stock_prices
        )
        SELECT
            s.symbol,
            s.name,
            lp.close_price,
            s.prediction,
            s.predicted_price,
            s.predicted_date,
            (lp.close_price - lp.prev_close_price) as change
        FROM
            stocks s
        JOIN
            latest_prices lp ON s.id = lp.stock_id
        WHERE
            lp.date = (SELECT MAX(date) FROM stock_prices WHERE stock_id = s.id)
    """
    params = []

    if symbol:
        query += " AND s.symbol = %s"
        params.append(symbol)
    
    cur.execute(query, tuple(params))
    rows = cur.fetchall()
    
    cur.close()
    conn.close()

    stocks_data = []
    for row in rows:
        symbol, name, close_price, prediction, predicted_price, predicted_date, change = row
        stocks_data.append({
            "symbol": symbol,
            "name": name,
            "price": close_price,
            "prediction": prediction,
            "predicted_price": predicted_price,
            "predicted_date": predicted_date.strftime('%Y-%m-%d') if predicted_date else None,
            "change": change if change is not None else 0.0
        })
    return stocks_data

def get_stock_historical_data_from_db(symbol: str):
    """Retrieves historical price data and indicators for a given stock symbol."""
    conn = get_db_connection()
    cur = conn.cursor()

    query = """
        SELECT
            sp.date,
            sp.open_price,
            sp.high_price,
            sp.low_price,
            sp.close_price,
            sp.volume,
            sp.rsi,
            sp.macd,
            sp.macd_signal,
            sp.sma20,
            sp.sma50,
            sp.ema12,
            sp.ema26,
            sp.bb_upper,
            sp.bb_middle,
            sp.bb_lower,
            sp.stoch_k,
            sp.stoch_d,
            sp.sma200
        FROM
            stock_prices sp
        JOIN
            stocks s ON sp.stock_id = s.id
        WHERE
            s.symbol = %s
        ORDER BY sp.date;
    """
    cur.execute(query, (symbol,))
    rows = cur.fetchall()
    
    cur.close()
    conn.close()

    historical_data = []
    for row in rows:
        (date, open_price, high_price, low_price, close_price, volume, rsi, macd, macd_signal,
         sma20, sma50, ema12, ema26, bb_upper, bb_middle, bb_lower, stoch_k, stoch_d, sma200) = row
        
        # Replace NaN with None for JSON compliance
        processed_row = {
            "date": date.strftime('%Y-%m-%d'),
            "open": open_price if not (isinstance(open_price, float) and math.isnan(open_price)) else None,
            "high": high_price if not (isinstance(high_price, float) and math.isnan(high_price)) else None,
            "low": low_price if not (isinstance(low_price, float) and math.isnan(low_price)) else None,
            "close": close_price if not (isinstance(close_price, float) and math.isnan(close_price)) else None,
            "volume": volume if not (isinstance(volume, float) and math.isnan(volume)) else None,
            "rsi": rsi if not (isinstance(rsi, float) and math.isnan(rsi)) else None,
            "macd": macd if not (isinstance(macd, float) and math.isnan(macd)) else None,
            "macd_signal": macd_signal if not (isinstance(macd_signal, float) and math.isnan(macd_signal)) else None,
            "sma20": sma20 if not (isinstance(sma20, float) and math.isnan(sma20)) else None,
            "sma50": sma50 if not (isinstance(sma50, float) and math.isnan(sma50)) else None,
            "ema12": ema12 if not (isinstance(ema12, float) and math.isnan(ema12)) else None,
            "ema26": ema26 if not (isinstance(ema26, float) and math.isnan(ema26)) else None,
            "bb_upper": bb_upper if not (isinstance(bb_upper, float) and math.isnan(bb_upper)) else None,
            "bb_middle": bb_middle if not (isinstance(bb_middle, float) and math.isnan(bb_middle)) else None,
            "bb_lower": bb_lower if not (isinstance(bb_lower, float) and math.isnan(bb_lower)) else None,
            "stoch_k": stoch_k if not (isinstance(stoch_k, float) and math.isnan(stoch_k)) else None,
            "stoch_d": stoch_d if not (isinstance(stoch_d, float) and math.isnan(stoch_d)) else None,
            "sma200": sma200 if not (isinstance(sma200, float) and math.isnan(sma200)) else None,
        }
        historical_data.append(processed_row)
    return historical_data

if __name__ == '__main__':
    create_tables()
    print("Database tables created successfully.")
