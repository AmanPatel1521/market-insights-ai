import psycopg2

import os
from urllib.parse import urlparse

# Replace with your actual PostgreSQL connection details
# DATABASE_URL will be provided by Render
DATABASE_URL = os.environ.get('DATABASE_URL')

def get_db_connection():
    """Establishes a connection to the PostgreSQL database."""
    if DATABASE_URL is None:
        print("---- DEBUG: DUMPING ENV VARS ----")
    print(os.environ)
    print("---- END DEBUG ----")
    raise ValueError("DATABASE_URL environment variable is not set")
    
    result = urlparse(DATABASE_URL)
    conn = psycopg2.connect(
        dbname=result.path[1:],
        user=result.username,
        password=result.password,
        host=result.hostname,
        port=result.port
    )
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

if __name__ == '__main__':
    create_tables()
    print("Database tables created successfully.")
