from __future__ import annotations
# Removed: ssl (unused), numpy (unused), random (unused)
from fastapi import FastAPI, HTTPException, UploadFile, File, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from collections import deque
from time import monotonic
from typing import Any, List, Dict, Optional
from PIL import Image
import io
from chart_analysis import check_gemini_access, daily_candles, gemini_chart, match_pattern
import json
import math
import os
import re
import shutil
import subprocess
import sys
import asyncio
from datetime import datetime, timezone
from apscheduler.schedulers.asyncio import AsyncIOScheduler
import pytesseract
from thefuzz import fuzz
from contextlib import asynccontextmanager
from pathlib import Path
import redis.asyncio as redis

from dotenv import dotenv_values

# Import models from the new models.py file
from models import Stock, StockDetail, HistoricalDataPoint, ImagePredictionResponse

# Import the refactored financial data API functions
from financial_data_api import CHART_PERIODS, chart_history, get_multiple_daily_prices, get_live_stock_detail_data
from market_stream import QuoteBook, subscription_groups
from timeframe_forecast import HORIZON, closed_bars, timeframe_forecast
from data_processing import ACTIONABLE_SIGNAL_PCT

# In-memory cache for stock data (will be used as a fallback)
stock_data_cache: Dict[str, Any] = {
    "data": [],
    "last_updated": None,
}

# Redis cache setup
redis_pool = None
REDIS_URL = os.environ.get("REDIS_URL") or dotenv_values(Path(__file__).with_name(".env")).get("REDIS_URL")
quotes = QuoteBook()

@asynccontextmanager
async def lifespan(app: FastAPI):
    global redis_pool
    if REDIS_URL:
        print("INFO: Connecting to Redis...")
        try:
            redis_pool = redis.from_url(REDIS_URL, decode_responses=True)
            await redis_pool.ping()
            print("INFO: Redis connection successful.")
        except Exception as e:
            print(f"ERROR: Failed to connect to Redis: {e}")
            redis_pool = None
    else:
        print("WARN: REDIS_URL not set. Using in-memory cache. This is not suitable for production with multiple workers.")

    # Include the initial refresh in the scheduler's single-instance limit.
    scheduler.add_job(update_all_stocks_job, 'interval', minutes=5,
                      next_run_time=datetime.now(timezone.utc), max_instances=1, coalesce=True)
    scheduler.start()
    print("INFO: APScheduler started. Stock data updates scheduled every 5 minutes.")
    tasks = [asyncio.create_task(quotes.stream(group))
             for group in subscription_groups(active_stock_names())]
    tasks.append(asyncio.create_task(publish_quotes()))
    try:
        yield
    finally:
        scheduler.shutdown()
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        if redis_pool:
            await redis_pool.aclose()

HOSTED = os.getenv("MARKET_HOSTED") == "1"
MAX_CHART_MB = 4 if HOSTED else 10
app = FastAPI(lifespan=lifespan)

# The hosted UI uses same-origin paths. Only local development needs CORS.
origins = [
    "http://localhost:3000",
    "http://localhost:3001",
    "http://127.0.0.1:3000",
    "http://127.0.0.1:3001",
]

if not HOSTED:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["GET", "POST"],
        allow_headers=["X-Market-Request"],
    )


class ChartRequests:
    """Per-instance backpressure, independent of the project's sign-in policy."""
    def __init__(self):
        self.starts = deque()
        self.active = 0

    def acquire(self):
        now = monotonic()
        while self.starts and now - self.starts[0] >= 60:
            self.starts.popleft()
        if self.active >= 2 or len(self.starts) >= 6:
            return False
        self.active += 1
        self.starts.append(now)
        return True


chart_requests = ChartRequests()


@app.middleware("http")
async def protect_chart_requests(request, call_next):
    if not HOSTED or request.method != "POST":
        return await call_next(request)
    # Vercel authenticates users. This non-simple header prevents a third-party
    # form from submitting a request using a signed-in visitor's cookies.
    if (request.headers.get("x-market-request") != "chart" or
            request.headers.get("sec-fetch-site", "same-origin") != "same-origin"):
        return JSONResponse({"detail": "Submit from the signed-in app."}, status_code=403)
    if not chart_requests.acquire():
        return JSONResponse({"detail": "Too many chart requests. Retry in a minute."},
                            status_code=429, headers={"Retry-After": "60"})
    try:
        return await call_next(request)
    finally:
        chart_requests.active -= 1

@app.middleware("http")
async def add_no_cache_header(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response

class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: str):
        async def send(connection):
            try:
                await asyncio.wait_for(connection.send_text(message), timeout=3)
            except Exception:
                self.disconnect(connection)

        await asyncio.gather(*(send(conn) for conn in self.active_connections))

manager = ConnectionManager()
scheduler = AsyncIOScheduler()

async def get_snapshots() -> List[Dict]:
    if redis_pool:
        try:
            cached_data = await redis_pool.get("stock_data_cache")
            if cached_data:
                return json.loads(cached_data)
        except Exception as e:
            print(f"ERROR: Failed to get data from Redis: {e}")
    # Fallback to in-memory cache
    return stock_data_cache.get("data", [])

async def get_stock_cache() -> List[Dict]:
    return [quotes.overlay(row) for row in await get_snapshots()]


async def stock_for_request(symbol: str):
    row = next((s for s in await get_stock_cache() if s["symbol"] == symbol), None)
    if row is not None or not scheduler.running:
        return row
    # A detail page or image upload can land on a different, still-cold instance.
    # Never pass an arbitrary URL segment to the data provider or replace the
    # shared market snapshot with a single-symbol result.
    name = active_stock_names().get(symbol)
    if not name:
        return None
    result = await get_multiple_daily_prices({symbol: name})
    stock = result.get(symbol)
    return quotes.overlay(stock.model_dump()) if stock else None


def stock_message(rows):
    return json.dumps([
        {k: None if isinstance(v, float) and not math.isfinite(v) else v
         for k, v in row.items()} for row in rows
    ], allow_nan=False)

async def publish_quotes():
    # Coalesce bursts per symbol. Every delta carries a complete stock row.
    while True:
        await asyncio.sleep(0.5)
        if not quotes.pending or not manager.active_connections:
            continue
        snapshots = await get_snapshots()
        pending, quotes.pending = quotes.pending, set()
        rows = []
        for row in snapshots:
            if row["symbol"] in pending:
                updated = quotes.overlay(row)
                if updated.get("quote_time"):
                    rows.append(updated)
        if rows:
            await manager.broadcast(stock_message(rows))

async def set_stock_cache(data: List[Stock]):
    if redis_pool:
        try:
            await redis_pool.set("stock_data_cache", json.dumps([s.model_dump() for s in data]), ex=3600) # Cache for 1 hour
        except Exception as e:
            print(f"ERROR: Failed to set data in Redis: {e}")
    # Also update in-memory cache as a fallback
    stock_data_cache["data"] = [s.model_dump() for s in data]
    stock_data_cache["last_updated"] = datetime.now(timezone.utc)

def is_nse_symbol(symbol: str) -> bool:
    return symbol.upper().endswith(".NS")

def is_supported_market_symbol(symbol: str) -> bool:
    symbol = symbol.upper()
    return is_nse_symbol(symbol) or symbol in EXTRA_MARKET_SYMBOL_NAMES

def market_symbol_key(symbol: str) -> str:
    symbol = symbol.upper()
    if is_nse_symbol(symbol):
        return symbol.replace(".NS", "")
    if symbol.endswith("-USD"):
        return symbol.replace("-USD", "")
    if symbol in {"GC=F", "XAUUSD=X"}:
        return "XAUUSD"
    return symbol

def to_nse_symbol(symbol: str) -> str:
    base_symbol = symbol.upper().split(".")[0]
    return f"{base_symbol}.NS"

def to_market_symbol(symbol: str) -> str:
    requested = symbol.strip().upper()
    compact = requested.replace("/", "").replace(" ", "")

    if requested in EXTRA_MARKET_SYMBOL_NAMES:
        return requested

    if compact in {"XAUUSD", "XAUUSD=X", "GC=F", "GOLD"}:
        return "GC=F"

    crypto_base = compact.removesuffix("-USD").removesuffix("USD")
    crypto_symbol = f"{crypto_base}-USD"
    if crypto_symbol in EXTRA_MARKET_SYMBOL_NAMES:
        return crypto_symbol

    if is_nse_symbol(requested):
        return requested

    return to_nse_symbol(requested)

def unique_supported_symbol_dicts(stocks_data: List[Dict]) -> List[Dict]:
    """Keep NSE plus explicit non-equity rows, and drop all BSE duplicates."""
    unique: Dict[str, Dict] = {}
    for stock in stocks_data:
        symbol = str(stock.get("symbol", "")).upper()
        if not is_supported_market_symbol(symbol):
            continue
        unique[market_symbol_key(symbol)] = {**stock, "symbol": symbol}
    return list(unique.values())

def json_safe_number(value: Any) -> float | None:
    """Convert numpy/pandas numeric values to JSON-safe floats."""
    if value is None:
        return None
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, (int, float)):
        numeric_value = float(value)
        if math.isnan(numeric_value) or math.isinf(numeric_value):
            return None
        return numeric_value
    return None

def _chart_symbols(text: str) -> set[str]:
    upper = text.upper()
    matches = []
    for symbol, name in active_stock_names().items():
        aliases = {symbol, market_symbol_key(symbol)}
        if symbol.endswith(".NS"):
            company = re.sub(r"\s+(?:LTD|LIMITED)\.?$", "", name.upper()).strip()
            if " " in company:
                aliases.add(company)
        if symbol.endswith("-USD"):
            aliases.update([symbol.replace("-", ""), symbol.replace("-", "/")])
        for alias in aliases:
            pattern = re.escape(alias).replace(r"\ ", r"\s+")
            for match in re.finditer(rf"(?<![\w.]){pattern}(?![\w.])", upper):
                matches.append((match.start(), match.end(), symbol))
    # "Bank of India" is a different stock from "State Bank of India".
    symbols = set()
    right = 0
    for start, end, symbol in sorted(matches, key=lambda m: (m[0], -m[1])):
        if end > right:
            symbols.add(symbol)
            right = end
    return symbols


def _extract_symbol_from_chart_text(text: str) -> str | None:
    matches = _chart_symbols(text)
    return next(iter(matches)) if len(matches) == 1 else None


def _chart_axis(text: str) -> list[float]:
    # Require multiple stand-alone price labels; exclude dates, volume and OHLC rows.
    labels = re.findall(r"(?m)^[ \t]*([0-9][0-9,]*\.\d{2,6})[ \t]*$", text)
    prices = [float(s.replace(",", "")) for s in labels]
    return prices if len(set(prices)) >= 5 else []


def _check_chart_scale(text: str, axis: list[float]):
    header = re.search(r"\bC\s*([\d,]+\.\d+)\b", text, re.I)
    extremes = re.findall(r"\b[HL]\s*([\d,]+\.\d+)\b", text, re.I)
    # A single OCR digit can be wrong. Require confirmation by both high and low.
    if axis and header and len(extremes) == 2:
        values = [float(s.replace(",", "")) for s in [header.group(1), *extremes]]
        if min(values) > max(axis) * 1.1 or max(values) < min(axis) * 0.9:
            raise HTTPException(422, "The chart header and plotted prices disagree. Use a chart showing the latest candle and its price axis.")


async def _read_vision(image_bytes, content_type):
    # A failed remote call must never turn into a retry for denied or exhausted keys.
    for attempt in range(2):
        result, reason = await asyncio.to_thread(gemini_chart, image_bytes, content_type)
        if reason != "unavailable" or attempt:
            return result, reason
        await asyncio.sleep(0.5)


def read_chart(image_bytes):
    try:
        with Image.open(io.BytesIO(image_bytes)) as image:
            if image.format not in {"JPEG", "PNG", "WEBP"} or image.width * image.height > 20_000_000:
                raise HTTPException(422, "Use a PNG, JPEG or WebP chart under 20 megapixels.")
            low, high = image.convert("L").getextrema()
            if low == high:
                raise HTTPException(422, "The image is blank. Choose a chart with a visible ticker.")
            mime = Image.MIME[image.format]
            if shutil.which("tesseract"):
                return pytesseract.image_to_string(image, timeout=12), mime
    except (OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(422, "The uploaded file is not a readable image.")
    except RuntimeError:
        pass

    if sys.platform == "darwin" and shutil.which("swift"):
        try:
            result = subprocess.run(
                ["swift", str(Path(__file__).with_name("read_chart.swift"))],
                input=image_bytes, capture_output=True, timeout=25, check=True,
            )
            return result.stdout.decode("utf-8", errors="replace"), mime
        except (OSError, subprocess.SubprocessError):
            pass
    return "", mime


async def local_image_forecast(text: str, image_bytes=None, reason=None):
    symbol = _extract_symbol_from_chart_text(text)
    if not symbol or not re.search(r"\d", text):
        raise HTTPException(422, "Could not identify one tracked symbol and chart prices. Use a clearer chart with a visible ticker.")
    stock = await stock_for_request(symbol)
    if not stock:
        raise HTTPException(503, f"No market forecast available for {symbol} yet. Try again after the next refresh.")
    if image_bytes and re.search(r"\b(?:daily|1\s*d|d1|1\s*day)\b", text, re.I):
        path = await asyncio.to_thread(daily_candles, image_bytes)
        if path is not None:
            history = await get_live_stock_detail_data(symbol)
            match = match_pattern(path, history) if history is not None else None
            if match:
                direction, move, count = match
                return ImagePredictionResponse(
                    prediction=direction, entry_price=stock["price"],
                    exit_price=stock["price"] * (1 + move), symbol=symbol,
                    source="pattern", gemini_status=reason,
                    rationale=(f"{len(path)} visible daily candles matched {count} historical patterns. "
                               f"Median five-session move: {move:+.2%} from the current market price."),
                )
    if not stock.get("predicted_price"):
        raise HTTPException(503, f"No market forecast available for {symbol} yet. Try again after the next refresh.")
    direction = "Hold"
    if "Buy" in stock["prediction"] and stock["predicted_price"] > stock["price"]:
        direction = "Long"
    elif "Sell" in stock["prediction"] and stock["predicted_price"] < stock["price"]:
        direction = "Short"
    return ImagePredictionResponse(
        prediction=direction, entry_price=stock["price"], exit_price=stock["predicted_price"],
        symbol=symbol, source="market", gemini_status=reason,
    )


async def update_all_stocks_job():
    """
    Background job to fetch stock data for all symbols and update the cache.
    """
    print("INFO: Running scheduled stock data update...")
    stocks_map = active_stock_names()
    starting = not await get_snapshots()
    all_symbols = list(stocks_map.keys())
    batch_size = 50
    batches = []
    if starting:
        # A full refresh processes almost 200 symbols. Show the first completed
        # forecasts early without ever replacing a warm cache with partial data.
        first = ["RELIANCE.NS", "HDFCBANK.NS", "INFY.NS", "TCS.NS", "ITC.NS", "SBIN.NS",
                 *EXTRA_MARKET_SYMBOL_NAMES]
        batches.append([s for s in first if s in stocks_map])
        all_symbols = [s for s in all_symbols if s not in first]
    batches.extend(all_symbols[i:i + batch_size] for i in range(0, len(all_symbols), batch_size))
    processed_stocks_map = {}

    for i, batch_symbol_list in enumerate(batches, start=1):
        if not batch_symbol_list:
            continue
        batch_symbols_map = {symbol: stocks_map[symbol] for symbol in batch_symbol_list}
        print(f"INFO: Processing batch {i}/{len(batches)}...")
        try:
            batch_processed_stocks = await get_multiple_daily_prices(batch_symbols_map)
            if batch_processed_stocks:
                processed_stocks_map.update(batch_processed_stocks)
                if starting and i < len(batches):
                    await set_stock_cache(list(processed_stocks_map.values()))
                    await manager.broadcast(stock_message(await get_stock_cache()))
            if i < len(batches):
                await asyncio.sleep(5)
        except Exception as e:
            print(f"ERROR: An error occurred in batch {i}: {e}")

    if processed_stocks_map:
        # A partial Yahoo outage should not remove other symbols or their quotes.
        for row in await get_snapshots():
            if row["symbol"] in stocks_map and row["symbol"] not in processed_stocks_map:
                processed_stocks_map[row["symbol"]] = Stock(**row)
        stock_list = list(processed_stocks_map.values())
        await set_stock_cache(stock_list)
        await manager.broadcast(stock_message(await get_stock_cache()))
        print(f"INFO: Cache updated and broadcasted for {len(stock_list)} stocks.")
    else:
        print("INFO: No stock data returned from processing job.")

@app.websocket("/ws/stock-updates")
async def websocket_endpoint(websocket: WebSocket):
    if HOSTED and websocket.headers.get("sec-fetch-site", "same-origin") != "same-origin":
        await websocket.close(code=1008)
        return
    await manager.connect(websocket)
    try:
        rows = unique_supported_symbol_dicts(await get_stock_cache())
        if rows:
            await websocket.send_text(stock_message(rows))
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(websocket)

# Stock names dictionary remains the same
STOCK_NAMES: Dict[str, str] = {
    "MOTHERSON.NS": "Samvardhana Motherson International Ltd",
    "IDFCFIRSTB.NS": "IDFC First Bank Ltd",
    "SJVN.NS": "SJVN Ltd",
    "MAHABANK.NS": "Bank of Maharashtra Ltd",
    "IRB.NS": "IRB Infrastructure Developers Ltd",
    "MSUMI.NS": "Motherson Sumi Wiring India Ltd",
    "IDBI.NS": "IDBI Bank Ltd",
    "SUZLON.NS": "Suzlon Energy Ltd",
    "GMRAIRPORT.NS": "GMR Airports Ltd",
    "NHPC.NS": "NHPC Ltd",
    "UJJIVANSFB.NS": "Ujjivan Small Finance Bank",
    "RENUKA.NS": "Shree Renuka Sugars",
    "TRIDENT.NS": "Trident Ltd",
    "YESBANK.NS": "Yes Bank Ltd",
    "IDEA.NS": "Vodafone Idea Ltd",
    "JPPOWER.NS": "Jaiprakash Power Ventures Ltd",
    "RVNL.NS": "Rail Vikas Nigam Ltd",
    "SOUTHBANK.NS": "South Indian Bank Ltd",
    "CENTRALBK.NS": "Central Bank of India",
    "INDIANB.NS": "Indian Bank",
    "UCOBANK.NS": "UCO Bank",
    "BANKINDIA.NS": "Bank of India",
    "UNIONBANK.NS": "Union Bank of India",
    "CANBK.NS": "Canara Bank",
    "RBLBANK.NS": "RBL Bank Ltd",
    "IDFC.NS": "IDFC Ltd",
    "GMRINFRA.NS": "GMR Infrastructure Ltd",
    "ADANIPOWER.NS": "Adani Power Ltd",
    "SUZLON.BO": "Suzlon Energy Ltd (BOM)",
    "JPPOWER.BO": "Jaiprakash Power Ventures Ltd (BOM)",
    "IDEA.BO": "Vodafone Idea Ltd (BOM)",
    "YESBANK.BO": "Yes Bank Ltd (BOM)",
    "TRIDENT.BO": "Trident Ltd (BOM)",
    "RVNL.BO": "Rail Vikas Nigam Ltd (BOM)",
    "PNBHOUSING.BO": "PNB Housing Finance Ltd (BOM)",
    "CENTRALBK.BO": "Central Bank of India (BOM)",
    "INDIANB.BO": "Indian Bank (BOM)",
    "UCOBANK.BO": "UCO Bank (BOM)",
    "BANKINDIA.BO": "Bank of India (BOM)",
    "UNIONBANK.BO": "Union Bank of India (BOM)",
    "CANBK.BO": "Canara Bank (BOM)",
    "RBLBANK.BO": "RBL Bank Ltd (BOM)",
    "IDFC.BO": "IDFC Ltd (BOM)",
    "GMRINFRA.BO": "GMR Infrastructure Ltd (BOM)",
    "ADANIPOWER.BO": "Adani Power Ltd (BOM)",
    "TATAPOWER.BO": "Tata Power Co. Ltd (BOM)",
    "RECLTD.BO": "REC Ltd (BOM)",
    "IRCTC.NS": "Indian Railway Catering & Tourism Corporation Ltd",
    "CONCOR.NS": "Container Corporation of India Ltd",
    "NBCC.NS": "NBCC (India) Ltd",
    "MMTC.NS": "MMTC Ltd",
    "STCINDIA.NS": "State Trading Corporation of India Ltd",
    "GMDC.NS": "Gujarat Mineral Development Corporation Ltd",
    "RITES.NS": "RITES Ltd",
    "NBCC.BO": "NBCC (India) Ltd (BOM)",
    "MMTC.BO": "MMTC Ltd (BOM)",
    "STCINDIA.BO": "State Trading Corporation of India Ltd (BOM)",
    "MSTCLTD.BO": "MSTC Ltd (BOM)",
    "GMDC.BO": "Gujarat Mineral Development Corporation Ltd (BOM)",
    "RITES.BO": "RITES Ltd (BOM)",
    "SJVN.BO": "SJVN Ltd (BOM)",
    "MAHABANK.BO": "Bank of Maharashtra Ltd (BOM)",
    "IRB.BO": "IRB Infrastructure Developers Ltd (BOM)",
    "MSUMI.BO": "Motherson Sumi Wiring India Ltd (BOM)",
    "IDBI.BO": "IDBI Bank Ltd (BOM)",
    "NHPC.BO": "NHPC Ltd (BOM)",
    "UJJIVANSFB.BO": "Ujjivan Small Finance Bank (BOM)",
    "RENUKA.BO": "Shree Renuka Sugars (BOM)",
    "PFC.BO": "Power Finance Corporation Ltd (BOM)",
    "IRCTC.BO": "Indian Railway Catering & Tourism Corporation Ltd (BOM)",
    "CONCOR.BO": "Container Corporation of India Ltd (BOM)",
    "PUNJABCHEM.NS": "Punjab Chemicals & Crop Protection Ltd",
    "ORIENTCEM.NS": "Orient Cement Ltd",
    "ANDHRACEM.NS": "Andhra Cements Ltd",
    "SHAKTIPUMP.NS": "Shakti Pumps (India) Ltd",
    "WELCORP.NS": "Welspun Corp Ltd",
    "APLAPOLLO.NS": "APL Apollo Tubes Ltd",
    "RATNAMANI.NS": "Ratnamani Metals & Tubes Ltd",
    "JSL.NS": "Jindal Stainless Ltd",
    "NATIONALUM.NS": "National Aluminium Company Ltd",
    "NMDC.NS": "NMDC Ltd",
    "RAINBOW.NS": "Rainbow Children's Medicare Ltd",
    "ASTERDM.NS": "Aster DM Healthcare Ltd",
    "NARAYANA.NS": "Narayana Hrudayalaya Ltd",
    "MAXHEALTH.NS": "Max Healthcare Institute Ltd",
    "APOLLOHOSP.NS": "Apollo Hospitals Enterprise Ltd",
    "FORTIS.BO": "Fortis Healthcare Ltd (BOM)",
    "MAXHEALTH.BO": "Max Healthcare Institute Ltd (BOM)",
    "LALPATHLAB.BO": "Dr. Lal PathLabs Ltd (BOM)",
    "METROPOLIS.BO": "Metropolis Healthcare Ltd (BOM)",
    "DIXON.BO": "Dixon Technologies (India) Ltd (BOM)",
    "AMBER.BO": "Amber Enterprises India Ltd (BOM)",
    "POLYCAB.BO": "Polycab India Ltd (BOM)",
    "HAVELLS.BO": "Havells India Ltd (BOM)",
    "VOLTAS.BO": "Voltas Ltd (BOM)",
    "BLUESTARCO.BO": "Blue Star Ltd (BOM)",
    "IOC.NS": "Indian Oil Corporation Ltd.",
    "TATASTEEL.NS": "Tata Steel Ltd.",
    "IRFC.NS": "Indian Railway Finance Corp Ltd.",
    "PNB.NS": "Punjab National Bank",
    "MANINFRA.NS": "Man Infraconstruction Ltd.",
    "HUDCO.NS": "Housing & Urban Development Corporation Ltd.",
    "GAIL.NS": "GAIL (India) Ltd.",
    "BHEL.NS": "Bharat Heavy Electricals Ltd.",
    "NTPC.NS": "NTPC Ltd",
    "POWERINDIA.NS": "Hitachi Energy India Ltd",
    "COALINDIA.NS": "Coal India Ltd",
    "ONGC.NS": "Oil & Natural Gas Corporation Ltd",
    "BPCL.NS": "Bharat Petroleum Corporation Ltd",
    "HPCL.NS": "Hindustan Petroleum Corporation Ltd",
    "MGL.NS": "Mahanagar Gas Ltd",
    "IGL.NS": "Indraprastha Gas Ltd",
    "GUJGAS.NS": "Gujarat Gas Ltd",
    "CHENNPETRO.NS": "Chennai Petroleum Corporation Ltd",
    "MRPL.NS": "Mangalore Refinery and Petrochemicals Ltd",
    "GAILINDIA.NS": "GAIL (India) Ltd",
    "BEL.NS": "Bharat Electronics Ltd",
    "HAL.NS": "Hindustan Aeronautics Ltd",
    "BEML.NS": "BEML Ltd",
    "GRSE.NS": "Garden Reach Shipbuilders & Engineers Ltd",
    "COCHINSHIP.NS": "Cochin Shipyard Ltd",
    "NTPC.BO": "NTPC Ltd (BOM)",
    "POWERGRID.BO": "Power Grid Corporation of India Ltd (BOM)",
    "COALINDIA.BO": "Coal India Ltd (BOM)",
    "ONGC.BO": "Oil & Natural Gas Corporation Ltd (BOM)",
    "OIL.BO": "Oil India Ltd (BOM)",
    "BPCL.BO": "Bharat Petroleum Corporation Ltd (BOM)",
    "HPCL.BO": "Hindustan Petroleum Corporation Ltd (BOM)",
    "MGL.BO": "Mahanagar Gas Ltd (BOM)",
    "IGL.BO": "Indraprastha Gas Ltd (BOM)",
    "GUJGAS.BO": "Gujarat Gas Ltd (BOM)",
    "GSPL.BO": "Gujarat State Petronet Ltd (BOM)",
    "PETRONET.BO": "Petronet LNG Ltd (BOM)",
    "CHENNPETRO.BO": "Chennai Petroleum Corporation Ltd (BOM)",
    "MRPL.BO": "Mangalore Refinery and Petrochemicals Ltd (BOM)",
    "GAILINDIA.BO": "GAIL (India) Ltd (BOM)",
    "BEL.BO": "Bharat Electronics Ltd (BOM)",
    "HAL.BO": "Hindustan Aeronautics Ltd (BOM)",
    "BEML.BO": "BEML Ltd (BOM)",
    "GRSE.BO": "Garden Reach Shipbuilders & Engineers Ltd (BOM)",
    "COCHINSHIP.BO": "Cochin Shipyard Ltd (BOM)",
    "IOC.BO": "Indian Oil Corporation Ltd (BOM)",
    "TATASTEEL.BO": "Tata Steel Ltd (BOM)",
    "IRFC.BO": "Indian Railway Finance Corp Ltd (BOM)",
    "PNB.BO": "Punjab National Bank (BOM)",
    "NATIONALUM.BO": "National Aluminium Company Ltd (BOM)",
    "MANINFRA.BO": "Man Infraconstruction Ltd (BOM)",
    "HUDCO.BO": "Housing & Urban Development Corporation Ltd (BOM)",
    "GAIL.BO": "GAIL (India) Ltd (BOM)",
    "BHEL.BO": "Bharat Heavy Electricals Ltd (BOM)",
    "PUNJABCHEM.BO": "Punjab Chemicals & Crop Protection Ltd (BOM)",
    "ORIENTCEM.BO": "Orient Cement Ltd (BOM)",
    "ANDHRACEM.BO": "Andhra Cements Ltd (BOM)",
    "SHAKTIPUMP.BO": "Shakti Pumps (India) Ltd (BOM)",
    "JINDALSAW.BO": "Jindal Saw Ltd (BOM)",
    "WELCORP.BO": "Welspun Corp Ltd (BOM)",
    "APLAPOLLO.BO": "APL Apollo Tubes Ltd (BOM)",
    "RATNAMANI.BO": "Ratnamani Metals & Tubes Ltd (BOM)",
    "JSL.BO": "Jindal Stainless Ltd (BOM)",
    "HINDZINC.BO": "Hindustan Zinc Ltd (BOM)",
    "NMDC.BO": "NMDC Ltd (BOM)",
    "RAINBOW.BO": "Rainbow Children's Medicare Ltd (BOM)",
    "ASTERDM.BO": "Aster DM Healthcare Ltd (BOM)",
    "NARAYANA.BO": "Narayana Hrudayalaya Ltd (BOM)",
    "APOLLOHOSP.BO": "Apollo Hospitals Enterprise Ltd (BOM)",
    "POWERGRID.NS": "Power Grid Corporation of India",
    "WIPRO.NS": "Wipro",
    "BANKBARODA.NS": "Bank of Baroda",
    "NARMADA.NS": "Narmada Agrobase Ltd",
    "HINDCOPPER.NS": "Hindustan Copper Ltd.",
    "VEDL.NS": "Vedanta Ltd",
    "HINDALCO.NS": "Hindalco Industries Ltd",
    "JINDALSTEL.NS": "Jindal Steel & Power Ltd",
    "JSWSTEEL.NS": "JSW Steel Ltd",
    "TATACHEM.NS": "Tata Chemicals Ltd",
    "UPL.NS": "UPL Ltd",
    "PIIND.NS": "PI Industries Ltd",
    "GODREJCP.NS": "Godrej Consumer Products Ltd",
    "DABUR.NS": "Dabur India Ltd",
    "MARICO.NS": "Marico Ltd",
    "COLPAL.NS": "Colgate-Palmolive (India) Ltd",
    "PGHL.NS": "Procter & Gamble Health Ltd",
    "GILLETTE.NS": "Gillette India Ltd",
    "NESTLEIND.NS": "Nestle India Ltd",
    "BRITANNIA.NS": "Britannia Industries Ltd",
    "JUBLFOOD.NS": "Jubilant FoodWorks Ltd",
    "MCDOWELL-N.NS": "United Spirits Ltd",
    "UBL.NS": "United Breweries Ltd",
    "RADICO.NS": "Radico Khaitan Ltd",
    "VBL.NS": "Varun Beverages Ltd",
    "DMART.NS": "Avenue Supermarts Ltd",
    "TRENT.NS": "Trent Ltd",
    "VEDL.BO": "Vedanta Ltd (BOM)",
    "HINDALCO.BO": "Hindalco Industries Ltd (BOM)",
    "JINDALSTEL.BO": "Jindal Steel & Power Ltd (BOM)",
    "JSWSTEEL.BO": "JSW Steel Ltd (BOM)",
    "TATACHEM.BO": "Tata Chemicals Ltd (BOM)",
    "UPL.BO": "UPL Ltd (BOM)",
    "PIIND.BO": "PI Industries Ltd (BOM)",
    "GODREJCP.BO": "Godrej Consumer Products Ltd (BOM)",
    "DABUR.BO": "Dabur India Ltd (BOM)",
    "MARICO.BO": "Marico Ltd (BOM)",
    "COLPAL.BO": "Colgate-Palmolive (India) Ltd (BOM)",
    "PGHL.BO": "Procter & Gamble Health Ltd (BOM)",
    "GILLETTE.BO": "Gillette India Ltd (BOM)",
    "NESTLEIND.BO": "Nestle India Ltd (BOM)",
    "BRITANNIA.BO": "Britannia Industries Ltd (BOM)",
    "JUBLFOOD.BO": "Jubilant FoodWorks Ltd (BOM)",
    "MCDOWELL-N.BO": "United Spirits Ltd (BOM)",
    "UBL.BO": "United Breweries Ltd (BOM)",
    "RADICO.BO": "Radico Khaitan Ltd (BOM)",
    "VBL.BO": "Varun Beverages Ltd (BOM)",
    "WIPRO.BO": "Wipro Ltd (BOM)",
    "INFY.BO": "Infosys Ltd (BOM)",
    "TCS.BO": "Tata Consultancy Services Ltd (BOM)",
    "HCLTECH.BO": "HCL Technologies Ltd (BOM)",
    "TECHM.BO": "Tech Mahindra Ltd (BOM)",
    "LTTS.BO": "L&T Technology Services Ltd (BOM)",
    "PERSISTENT.BO": "Persistent Systems Ltd (BOM)",
    "MPHASIS.BO": "Mphasis Ltd (BOM)",
    "LTI.BO": "Larsen & Toubro Infotech Ltd (BOM)",
    "MINDTREE.BO": "Mindtree Ltd (BOM)",
    "COFORGE.NS": "Coforge Ltd",
    "MINDTREE.NS": "Mindtree Ltd",
    "LTI.NS": "Larsen & Toubro Infotech Ltd",
    "MPHASIS.NS": "Mphasis Ltd",
    "PERSISTENT.NS": "Persistent Systems Ltd",
    "LTTS.NS": "L&T Technology Services Ltd",
    "TATAELXSI.NS": "Tata Elxsi Ltd",
    "SONATSOFTW.NS": "Sonata Software Ltd",
    "KPITTECH.NS": "KPIT Technologies Ltd",
    "CYIENT.NS": "Cyient Ltd",
    "COFORGE.BO": "Coforge Ltd (BOM)",
    "TATAELXSI.BO": "Tata Elxsi Ltd (BOM)",
    "SONATSOFTW.BO": "Sonata Software Ltd (BOM)",
    "KPITTECH.BO": "KPIT Technologies Ltd (BOM)",
    "CYIENT.BO": "Cyient Ltd (BOM)",
    "L&TFH.NS": "L&T Finance Holdings Ltd",
    "CHOLAFIN.NS": "Cholamandalam Investment and Finance Company Ltd",
    "SHRIRAMFIN.NS": "Shriram Finance Ltd",
    "M&MFIN.NS": "Mahindra & Mahindra Financial Services Ltd",
    "BAJAJHLDNG.NS": "Bajaj Holdings & Investment Ltd",
    "MUTHOOTFIN.NS": "Muthoot Finance Ltd",
    "MANAPPURAM.NS": "Manappuram Finance Ltd",
    "SRTRANSFIN.NS": "Shriram Transport Finance Company Ltd",
    "ASIANPAINT.NS": "Asian Paints Ltd",
    "BERGEPAINT.NS": "Berger Paints India Ltd",
    "PIDILITIND.NS": "Pidilite Industries Ltd",
    "SRF.NS": "SRF Ltd",
    "DEEPAKNTR.NS": "Deepak Nitrite Ltd",
    "ALKEM.NS": "Alkem Laboratories Ltd",
    "CADILAHC.NS": "Cadila Healthcare Ltd",
    "DRREDDY.NS": "Dr. Reddy's Laboratories Ltd",
    "CIPLA.NS": "Cipla Ltd",
    "SUNPHARMA.NS": "Sun Pharmaceutical Industries Ltd",
    "LUPIN.NS": "Lupin Ltd",
    "AUROPHARMA.NS": "Aurobindo Pharma Ltd",
    "BIOCON.NS": "Biocon Ltd",
    "DIVISLAB.NS": "Divi's Laboratories Ltd",
    "IPCALAB.NS": "IPCA Laboratories Ltd",
    "LAURUSLABS.NS": "Laurus Labs Ltd",
    "GRANULES.NS": "Granules India Ltd",
    "NATCOPHARM.NS": "Natco Pharma Ltd",
    "SYNGENE.NS": "Syngene International Ltd",
    "FORTIS.NS": "Fortis Healthcare Ltd",
    "LALPATHLAB.NS": "Dr. Lal PathLabs Ltd",
    "METROPOLIS.NS": "Metropolis Healthcare Ltd",
    "DIXON.NS": "Dixon Technologies (India) Ltd",
    "AMBER.NS": "Amber Enterprises India Ltd",
    "POLYCAB.NS": "Polycab India Ltd",
    "HAVELLS.NS": "Havells India Ltd",
    "VOLTAS.NS": "Voltas Ltd",
    "BLUESTARCO.NS": "Blue Star Ltd",
    "ASIANPAINT.BO": "Asian Paints Ltd (BOM)",
    "BERGEPAINT.BO": "Berger Paints India Ltd (BOM)",
    "PIDILITIND.BO": "Pidilite Industries Ltd (BOM)",
    "SRF.BO": "SRF Ltd (BOM)",
    "DEEPAKNTR.BO": "Deepak Nitrite Ltd (BOM)",
    "ALKEM.BO": "Alkem Laboratories Ltd (BOM)",
    "CADILAHC.BO": "Cadila Healthcare Ltd (BOM)",
    "DRL.BO": "Dr. Reddy's Laboratories Ltd (BOM)",
    "CIPLA.BO": "Cipla Ltd (BOM)",
    "SUNPHARMA.BO": "Sun Pharmaceutical Industries Ltd (BOM)",
    "LUPIN.BO": "Lupin Ltd (BOM)",
    "AUROPHARMA.BO": "Aurobindo Pharma Ltd (BOM)",
    "BIOCON.BO": "Biocon Ltd (BOM)",
    "DIVISLAB.BO": "Divi's Laboratories Ltd (BOM)",
    "IPCALAB.BO": "IPCA Laboratories Ltd (BOM)",
    "LAURUSLABS.BO": "Laurus Labs Ltd (BOM)",
    "GRANULES.BO": "Granules India Ltd (BOM)",
    "NATCOPHARM.BO": "Natco Pharma Ltd (BOM)",
    "SYNGENE.BO": "Sygene International Ltd (BOM)",
    "HDFCBANK.NS": "HDFC Bank Ltd",
    "ICICIBANK.NS": "ICICI Bank Ltd",
    "AXISBANK.NS": "Axis Bank Ltd",
    "SBIN.NS": "State Bank of India",
    "BAJFINANCE.NS": "Bajaj Finance Ltd",
    "BAJAJFINSV.NS": "Bajaj Finserv Ltd",
    "RELIANCE.NS": "Reliance Industries Ltd",
    "HDFCBANK.BO": "HDFC Bank Ltd (BOM)",
    "ICICIBANK.BO": "ICICI Bank Ltd (BOM)",
    "AXISBANK.BO": "Axis Bank Ltd (BOM)",
    "SBIN.BO": "State Bank of India (BOM)",
    "BAJFINANCE.BO": "Bajaj Finance Ltd (BOM)",
    "BAJAJFINSV.BO": "Bajaj Finserv Ltd (BOM)",
    "RELIANCE.BO": "Reliance Industries Ltd (BOM)",
    "KOTAKBANK.NS": "Kotak Mahindra Bank Ltd",
    "INDUSINDBK.NS": "IndusInd Bank Ltd",
    "BANDHANBNK.NS": "Bandhan Bank Ltd",
    "AUBANK.NS": "AU Small Finance Bank Ltd",
    "ITC.NS": "ITC",
    "HERITGFOOD.NS": "Heritage Foods",
    "GUJENERGY.NS": "Gujarat Energy Ltd (formerly Gujarat Gas Ltd)",
    "APOLLOTYRE.NS": "Apollo Tyres Ltd.",
    "SUNTV.NS": "Sun TV Network Ltd.",
    "CUMMINSIND.NS": "Cummins India Ltd.",
    "EXIDEIND.NS": "Exide Industries Ltd.",
    "BOSCHLTD.NS": "Bosch Ltd.",
    "EICHERMOT.NS": "Eicher Motors Ltd",
    "M&M.NS": "Mahindra & Mahindra Ltd",
    "TATAMOTORS.NS": "Tata Motors Ltd",
    "MARUTI.NS": "Maruti Suzuki India Ltd",
    "BAJAJ-AUTO.NS": "Bajaj Auto Ltd",
    "HEROMOTOCO.NS": "Hero MotoCorp Ltd",
    "TVSMOTOR.NS": "TVS Motor Company Ltd",
    "ASHOKLEY.NS": "Ashok Leyland Ltd",
    "MOTHERSUMI.NS": "Motherson Sumi Systems Ltd",
    "SAMVARDHANA.NS": "Samvardhana Motherson International Ltd",
    "BALKRISIND.NS": "Balkrishna Industries Ltd",
    "CEAT.NS": "CEAT Ltd",
    "MRF.NS": "MRF Ltd",
    "JKTYRE.NS": "JK Tyre & Industries Ltd",
    "BHARATFORG.NS": "Bharat Forge Ltd",
    "ENDURANCE.NS": "Endurance Technologies Ltd",
    "SUNDRMFAST.NS": "Sundram Fasteners Ltd",
    "RAMCOCEM.NS": "The Ramco Cements Ltd",
    "EICHERMOT.BO": "Eicher Motors Ltd (BOM)",
    "M&M.BO": "Mahindra & Mahindra Ltd (BOM)",
    "TATAMOTORS.BO": "Tata Motors Ltd (BOM)",
    "MARUTI.BO": "Maruti Suzuki India Ltd (BOM)",
    "BAJAJ-AUTO.BO": "Bajaj Auto Ltd (BOM)",
    "HEROMOTOCO.BO": "Hero MotoCorp Ltd (BOM)",
    "TVSMOTOR.BO": "TVS Motor Company Ltd (BOM)",
    "ASHOKLEY.BO": "Ashok Leyland Ltd (BOM)",
    "MOTHERSUMI.BO": "Motherson Sumi Systems Ltd (BOM)",
    "SAMVARDHANA.BO": "Samvardhana Motherson International Ltd (BOM)",
    "BALKRISIND.BO": "Balkrishna Industries Ltd (BOM)",
    "CEAT.BO": "CEAT Ltd (BOM)",
    "MRF.BO": "MRF Ltd (BOM)",
    "JKTYRE.BO": "JK Tyre & Industries Ltd (BOM)",
    "APOLLOTYRE.BO": "Apollo Tyres Ltd (BOM)",
    "BHARATFORG.BO": "Bharat Forge Ltd (BOM)",
    "ENDURANCE.BO": "Endurance Technologies Ltd (BOM)",
    "SUNDRMFAST.BO": "Sundram Fasteners Ltd (BOM)",
    "RAMCOCEM.BO": "The Ramco Cements Ltd (BOM)",
    "TITAN.NS": "Titan Company Ltd",
    "ULTRACEMCO.NS": "UltraTech Cement Ltd",
    "GRASIM.NS": "Grasim Industries Ltd",
    "SHREECEM.NS": "Shree Cement Ltd",
    "ACC.NS": "ACC Ltd",
    "AMBUJACEM.NS": "Ambuja Cements Ltd",
    "DALMIABHA.NS": "Dalmia Bharat Ltd",
    "ULTRACEMCO.BO": "UltraTech Cement Ltd (BOM)",
    "GRASIM.BO": "Grasim Industries Ltd (BOM)",
    "SHREECEM.BO": "Shree Cement Ltd (BOM)",
    "ACC.BO": "ACC Ltd (BOM)",
    "AMBUJACEM.BO": "Ambuja Cement Ltd (BOM)",
    "DALMIABHA.BO": "Dalmia Bharat Ltd (BOM)",
    "ADANIENT.NS": "Adani Enterprises Ltd",
    "ADANIPORTS.NS": "Adani Ports and Special Economic Zone Ltd",
    "ADANIGREEN.NS": "Adani Green Energy Ltd",
    "ADANITRANS.NS": "Adani Transmission Ltd",
    "ADANIGAS.NS": "Adani Total Gas Ltd",
    "ADANIENT.BO": "Adani Enterprises Ltd (BOM)",
    "ADANIPORTS.BO": "Adani Ports and Special Economic Zone Ltd (BOM)",
    "ADANIGREEN.BO": "Adani Green Energy Ltd (BOM)",
    "ADANITRANS.BO": "Adani Transmission Ltd (BOM)",
    "ADANIGAS.BO": "Adani Total Gas Ltd (BOM)"
}

DEPRECATED_NSE_SYMBOLS = {
    "IDFC.NS",
    "GMRINFRA.NS",
    "GMDC.NS",
    "ANDHRACEM.NS",
    "NARAYANA.NS",
    "HPCL.NS",
    "MCDOWELL-N.NS",
    "GUJGAS.NS",
    "GAILINDIA.NS",
    "CADILAHC.NS",
    "SRTRANSFIN.NS",
    "MINDTREE.NS",
    "LTI.NS",
    "L&TFH.NS",
    "ADANITRANS.NS",
    "ADANIGAS.NS",
    "MOTHERSUMI.NS",
    "SAMVARDHANA.NS",
    "CEAT.NS",
    "DALMIABHA.NS",
    "TATAMOTORS.NS",
}

EXTRA_NSE_STOCK_NAMES: Dict[str, str] = {
    "INFY.NS": "Infosys Ltd",
    "TCS.NS": "Tata Consultancy Services Ltd",
    "HCLTECH.NS": "HCL Technologies Ltd",
    "HINDUNILVR.NS": "Hindustan Unilever Ltd",
    "BHARTIARTL.NS": "Bharti Airtel Ltd",
    "ZYDUSLIFE.NS": "Zydus Lifesciences Ltd",
    "LTF.NS": "L&T Finance Ltd",
    "ADANIENSOL.NS": "Adani Energy Solutions Ltd",
    "ATGL.NS": "Adani Total Gas Ltd",
    "DALBHARAT.NS": "Dalmia Bharat Ltd",
    "NH.NS": "Narayana Hrudayalaya Ltd",
    "UNITDSPR.NS": "United Spirits Ltd",
    "CEATLTD.NS": "CEAT Ltd",
    "HINDPETRO.NS": "Hindustan Petroleum Corporation Ltd",
}

EXTRA_MARKET_SYMBOL_NAMES: Dict[str, str] = {
    "BTC-USD": "Bitcoin USD",
    "ETH-USD": "Ethereum USD",
    "BNB-USD": "BNB USD",
    "XRP-USD": "XRP USD",
    "SOL-USD": "Solana USD",
    "DOGE-USD": "Dogecoin USD",
    "GC=F": "XAUUSD Gold Futures",
}

def active_stock_names() -> Dict[str, str]:
    stocks = {
        symbol: name
        for symbol, name in STOCK_NAMES.items()
        if is_nse_symbol(symbol) and symbol not in DEPRECATED_NSE_SYMBOLS
    }
    stocks.update(EXTRA_NSE_STOCK_NAMES)
    stocks.update(EXTRA_MARKET_SYMBOL_NAMES)
    return dict(sorted(stocks.items()))

@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.post("/api/gemini/check")
async def check_chart_provider():
    try:
        status = await asyncio.wait_for(asyncio.to_thread(check_gemini_access), timeout=18)
    except asyncio.TimeoutError:
        status = "timeout"
    return {"status": status}


@app.get("/api/top-stocks")
async def get_top_stocks(min_price: Optional[float] = None, max_price: Optional[float] = None):
    """
    Gets stocks from the cache with optional price filtering.
    Returns all stocks sorted by signal strength (no arbitrary cap).
    Uses a plain JSONResponse to safely serialise NaN → null.
    """
    import math, json

    cached_stocks_data = unique_supported_symbol_dicts(await get_stock_cache())
    if not cached_stocks_data:
        print("WARN: Stock cache is empty. Returning empty list.")
        return JSONResponse(content=[])

    cached_stocks = [Stock(**s) for s in cached_stocks_data]

    if min_price is not None:
        cached_stocks = [s for s in cached_stocks if (json_safe_number(s.price) or 0) >= min_price]
    if max_price is not None:
        cached_stocks = [s for s in cached_stocks if (json_safe_number(s.price) or 0) <= max_price]

    prediction_order = {"Strong Buy": 5, "Buy": 4, "Hold": 3, "Sell": 2, "Strong Sell": 1}
    cached_stocks.sort(key=lambda x: (prediction_order.get(x.prediction, 0), json_safe_number(x.price) or 0), reverse=True)

    # Serialise to dict and replace NaN/Inf with None so JSON.parse never crashes
    def sanitise(v):
        if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
            return None
        return v

    result = []
    for s in cached_stocks:
        d = s.model_dump()
        result.append({k: sanitise(v) for k, v in d.items()})

    # Use standard json with NaN-safe serialisation
    return JSONResponse(content=json.loads(json.dumps(result)))

@app.get("/api/search-stocks", response_model=List[Stock])
async def search_stocks(query: str):
    """
    Searches for stocks in the cache based on a query string.
    """
    cached_stocks_data = unique_supported_symbol_dicts(await get_stock_cache())
    if not cached_stocks_data:
        print("WARN: Stock cache is empty. Returning empty list for search request.")
        return []

    cached_stocks = [Stock(**s) for s in cached_stocks_data]
    
    search_results = []
    for stock in cached_stocks:
        score = fuzz.token_set_ratio(query.lower(), stock.name.lower())
        starts_with = stock.name.lower().startswith(query.lower()) or stock.symbol.lower().startswith(query.lower())
        
        if starts_with or score > 75:
            search_results.append((stock, starts_with, score))
            
    search_results.sort(key=lambda x: (x[1], x[2]), reverse=True)
    return [stock for stock, _, _ in search_results]


@app.get("/api/chart/{symbol}")
async def get_chart(symbol: str, interval: str = "1d", include_forecast: bool = False):
    ticker = to_market_symbol(symbol)
    if ticker not in active_stock_names():
        raise HTTPException(404, "Unknown market symbol.")
    if interval not in CHART_PERIODS:
        raise HTTPException(422, "Unsupported chart interval.")
    try:
        frame = await asyncio.to_thread(chart_history, ticker, interval)
    except Exception:
        frame = None
    if frame is None or frame.empty:
        raise HTTPException(503, "History unavailable for this interval.")
    rows = history_rows(frame, intraday=interval.endswith(("m", "h")))
    if not rows:
        raise HTTPException(503, "History unavailable for this interval.")
    if include_forecast:
        if interval == "1d":
            # Reuse the same news-confirmed daily prediction as /api/stock.
            stock = await stock_for_request(ticker)
            forecast = None
            if stock and stock.get("predicted_price") is not None:
                forecast = {
                    "interval": interval, "horizon": HORIZON, "origin": stock.get("price_date"),
                    "price": stock["price"], "predicted_price": stock["predicted_price"],
                    "prediction": stock["prediction"], "threshold_pct": ACTIONABLE_SIGNAL_PCT,
                }
        else:
            complete = closed_bars(frame, ticker, interval)
            forecast = await asyncio.to_thread(timeframe_forecast, complete, interval)
        return {"symbol": ticker, "interval": interval, "bars": rows, "forecast": forecast}
    return rows


@app.get("/api/stock/{symbol}", response_model=StockDetail)
async def get_stock_detail(symbol: str):
    print(f"Fetching stock detail for symbol: {symbol}")
    yf_symbol = to_market_symbol(symbol)

    base_stock_data_dict = await stock_for_request(yf_symbol)

    if not base_stock_data_dict:
        if yf_symbol not in active_stock_names():
            raise HTTPException(status_code=404, detail="Unknown market symbol.")
        raise HTTPException(status_code=503, detail="Market data is temporarily unavailable.")

    historical_df = await get_live_stock_detail_data(yf_symbol)
    if historical_df is None:
        raise HTTPException(status_code=404, detail=f"Could not fetch live historical data for {symbol}.")

    historical_data_list = history_rows(historical_df)
    # Quotes may have moved during the history download.
    refreshed = next((row for row in await get_stock_cache() if row["symbol"] == yf_symbol), base_stock_data_dict)
    return StockDetail(**refreshed, historical_data=historical_data_list)


def history_rows(historical_df, *, intraday=False):
    historical_data_list = []
    for index, row in historical_df.iterrows():
        open_price = json_safe_number(row.get('Open'))
        high_price = json_safe_number(row.get('High'))
        low_price = json_safe_number(row.get('Low'))
        close_price = json_safe_number(row.get('Close'))
        volume = json_safe_number(row.get('Volume'))

        if None in (open_price, high_price, low_price, close_price, volume):
            continue

        historical_data_list.append(
            HistoricalDataPoint(
                date=index.isoformat() if intraday else index.strftime('%Y-%m-%d'),
                open=open_price,
                high=high_price,
                low=low_price,
                close=close_price,
                volume=volume,
                rsi=json_safe_number(row.get('RSI')),
                macd=json_safe_number(row.get('MACD')),
                macd_signal=json_safe_number(row.get('MACD_Signal')),
                sma20=json_safe_number(row.get('SMA20')),
                sma50=json_safe_number(row.get('SMA50')),
                ema12=json_safe_number(row.get('EMA12')),
                ema26=json_safe_number(row.get('EMA26')),
                bb_upper=json_safe_number(row.get('BB_upper')),
                bb_middle=json_safe_number(row.get('BB_middle')),
                bb_lower=json_safe_number(row.get('BB_lower')),
                stoch_k=json_safe_number(row.get('STOCH_K')),
                stoch_d=json_safe_number(row.get('STOCH_D')),
                sma200=json_safe_number(row.get('SMA200')),
                adx=json_safe_number(row.get('ADX')),
                cci=json_safe_number(row.get('CCI')),
                ichimoku_a=json_safe_number(row.get('ichimoku_a')),
                ichimoku_b=json_safe_number(row.get('ichimoku_b')),
                ichimoku_base_line=json_safe_number(row.get('ichimoku_base_line')),
                ichimoku_conversion_line=json_safe_number(row.get('ichimoku_conversion_line')),
            )
        )

    return historical_data_list

@app.post("/api/predict_from_image", response_model=ImagePredictionResponse)
async def predict_from_image(file: UploadFile = File(...)):
    limit = MAX_CHART_MB * 1024 * 1024
    image_bytes = await file.read(limit + 1)
    if len(image_bytes) > limit:
        raise HTTPException(413, f"Chart images must be {MAX_CHART_MB} MB or smaller.")
    text, content_type = await asyncio.to_thread(read_chart, image_bytes)
    matches = _chart_symbols(text)
    if len(matches) > 1:
        raise HTTPException(422, "Multiple tickers detected. Crop to one chart with its price axis.")
    axis = _chart_axis(text)
    _check_chart_scale(text, axis)
    try:
        result, reason = await asyncio.wait_for(_read_vision(image_bytes, content_type), timeout=35)
    except asyncio.TimeoutError:
        result, reason = None, "timeout"
    if isinstance(result, dict):
        try:
            label = str(result["symbol"])
            symbol = _extract_symbol_from_chart_text(label) or to_market_symbol(label)
            direction = result["prediction"]
            prices = (result["entry_price"], result["exit_price"])
            if not all(type(p) in (int, float) and math.isfinite(p) and p > 0 for p in prices):
                raise ValueError("Invalid chart prices")
            entry, target = prices
            if (symbol not in active_stock_names() or direction not in {"Long", "Short", "Hold"}
                    or (matches and symbol not in matches)
                    or (axis and not min(axis) * 0.98 <= entry <= max(axis) * 1.02)
                    or (direction == "Long" and target <= entry)
                    or (direction == "Short" and target >= entry)):
                raise ValueError("Inconsistent image response")
            rationale = result.get("rationale")
            return ImagePredictionResponse(
                prediction=direction, entry_price=entry, exit_price=target,
                symbol=symbol, source="vision", gemini_status="ok",
                rationale=rationale[:300] if isinstance(rationale, str) else None,
            )
        except (KeyError, TypeError, ValueError, OverflowError):
            reason = "unreadable"
    if re.search(r"\b(?:published on|created with)\b.*\b20\d\d\b", text, re.I):
        if reason in ("unavailable", "timeout", "quota"):
            raise HTTPException(503, "Gemini is temporarily unavailable or rate limited. Please retry the chart later.")
        if reason in ("blocked_key", "access_denied", "model_unavailable", "not_configured"):
            raise HTTPException(503, "Cannot analyze this dated chart. Check Gemini access in Settings.")
        raise HTTPException(422, "Could not verify the screenshot's last candle. A current market quote cannot replace a historical chart price.")
    return await local_image_forecast(text, image_bytes, reason or "unreadable")
