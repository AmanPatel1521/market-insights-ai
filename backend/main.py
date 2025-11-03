from __future__ import annotations
import ssl
from fastapi import FastAPI, HTTPException, UploadFile, File, WebSocket, WebSocketDisconnect, Response
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Dict, Optional
from PIL import Image
import io
import google.generativeai as genai
import json
import os
import numpy as np
import random
import asyncio
from datetime import datetime, timezone
from apscheduler.schedulers.asyncio import AsyncIOScheduler
import pytesseract
from thefuzz import fuzz
from contextlib import asynccontextmanager
import redis.asyncio as redis

# Import models from the new models.py file
from models import Stock, StockDetail, HistoricalDataPoint, ImagePredictionResponse

# Import the refactored financial data API functions
from financial_data_api import get_multiple_daily_prices, get_live_stock_detail_data

# --- ADDED: Configure Gemini Model ---
# Configure the Gemini API key
api_key = os.environ.get("GOOGLE_API_KEY")
model = None
if not api_key:
    print("Warning: GOOGLE_API_KEY environment variable not set. Image prediction will fail.")
else:
    genai.configure(api_key=api_key)
    model = genai.GenerativeModel('gemini-pro-vision')
# ------------------------------------

# In-memory cache for stock data (will be used as a fallback)
stock_data_cache: Dict[str, any] = {
    "data": [],
    "last_updated": None,
}

# Redis cache setup
redis_pool = None
REDIS_URL = os.environ.get("REDIS_URL")

@asynccontextmanager
async def lifespan(app: FastAPI):
    global redis_pool
    if REDIS_URL:
        print("INFO: Connecting to Redis...")
        try:
            # Create a custom SSL context to disable certificate verification (for debugging)
            ssl_context = ssl.create_default_context()
            ssl_context.check_hostname = False
            ssl_context.verify_mode = ssl.CERT_NONE

            redis_pool = redis.from_url(
                REDIS_URL,
                decode_responses=True,
                ssl_context=ssl_context
            )
            await redis_pool.ping()
            print("INFO: Redis connection successful.")
        except Exception as e:
            print(f"ERROR: Failed to connect to Redis: {e}")
            redis_pool = None
    else:
        print("WARN: REDIS_URL not set. Using in-memory cache. This is not suitable for production with multiple workers.")

    # # Startup logic
    # print("INFO: Triggering initial stock data fetch...")
    # asyncio.create_task(update_all_stocks_job())
    
    # scheduler.add_job(update_all_stocks_job, 'interval', minutes=15)
    # scheduler.start()
    # print("INFO: APScheduler started. Stock data updates scheduled.")
    
    yield
    
    # if redis_pool:
    #     await redis_pool.close()
    # # Shutdown logic
    # scheduler.shutdown()
    # print("INFO: APScheduler shut down.")

app = FastAPI(lifespan=lifespan)

# CORS Middleware
origins = [
    "http://localhost:3000",
    "https://market-insights-ai.vercel.app",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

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
        self.active_connections.remove(websocket)

    async def broadcast(self, message: str):
        for connection in self.active_connections:
            await connection.send_text(message)

manager = ConnectionManager()
scheduler = AsyncIOScheduler()

async def get_stock_cache() -> List[Dict]:
    if redis_pool:
        try:
            cached_data = await redis_pool.get("stock_data_cache")
            if cached_data:
                return json.loads(cached_data)
        except Exception as e:
            print(f"ERROR: Failed to get data from Redis: {e}")
    # Fallback to in-memory cache
    return stock_data_cache.get("data", [])

async def set_stock_cache(data: List[Stock]):
    if redis_pool:
        try:
            await redis_pool.set("stock_data_cache", json.dumps([s.model_dump() for s in data]), ex=3600) # Cache for 1 hour
        except Exception as e:
            print(f"ERROR: Failed to set data in Redis: {e}")
    # Also update in-memory cache as a fallback
    stock_data_cache["data"] = [s.model_dump() for s in data]
    stock_data_cache["last_updated"] = datetime.now(timezone.utc)

async def update_all_stocks_job():
    """
    Background job to fetch stock data for all symbols and update the cache.
    """
    print("INFO: Running scheduled stock data update...")
    all_symbols = list(STOCK_NAMES.keys())
    batch_size = 50
    processed_stocks_map = {}

    for i in range(0, len(all_symbols), batch_size):
        batch_symbol_list = all_symbols[i:i + batch_size]
        batch_symbols_map = {symbol: STOCK_NAMES[symbol] for symbol in batch_symbol_list}
        print(f"INFO: Processing batch {i//batch_size + 1}/{(len(all_symbols) + batch_size - 1)//batch_size}...")
        try:
            batch_processed_stocks = await get_multiple_daily_prices(batch_symbols_map)
            if batch_processed_stocks:
                processed_stocks_map.update(batch_processed_stocks)
            await asyncio.sleep(5)
        except Exception as e:
            print(f"ERROR: An error occurred in batch {i//batch_size + 1}: {e}")

    if processed_stocks_map:
        stock_list = list(processed_stocks_map.values())
        await set_stock_cache(stock_list)
        
        await manager.broadcast(json.dumps([stock.model_dump() for stock in stock_list]))
        print(f"INFO: Cache updated and broadcasted for {len(stock_list)} stocks.")
    else:
        print("INFO: No stock data returned from processing job.")

@app.websocket("/ws/stock-updates")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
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
    "POWERINDIA.NS": "Power Grid Corporation of India Ltd",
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
    "NARMADA.NS": "Narmada Macplast",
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
    "DRL.NS": "Dr. Reddy's Laboratories Ltd",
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
    "GUJGASLTD.NS": "Gujarat Gas Ltd.",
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

@app.get("/health")
def health_check():
    return {"status": "ok"}

@app.get("/api/top-stocks", response_model=List[Stock])
async def get_top_stocks(min_price: Optional[float] = None, max_price: Optional[float] = None):
    """
    Gets the top 10 stocks from the cache, with optional price filtering.
    """
    cached_stocks_data = await get_stock_cache()
    if not cached_stocks_data:
        print("WARN: Stock cache is empty. Returning empty list for top-10 request.")
        return []

    cached_stocks = [Stock(**s) for s in cached_stocks_data]

    # Filter stocks based on the price range
    filtered_stocks = cached_stocks
    if min_price is not None:
        filtered_stocks = [s for s in filtered_stocks if s.price >= min_price]
    if max_price is not None:
        filtered_stocks = [s for s in filtered_stocks if s.price <= max_price]

    # Sort and return the top 10
    prediction_order = {"Strong Buy": 5, "Buy": 4, "Hold": 3, "Sell": 2, "Strong Sell": 1}
    filtered_stocks.sort(key=lambda x: (prediction_order.get(x.prediction, 0), x.price), reverse=True)
    
    return filtered_stocks[:10]

@app.get("/api/search-stocks", response_model=List[Stock])
async def search_stocks(query: str):
    """
    Searches for stocks in the cache based on a query string.
    """
    cached_stocks_data = await get_stock_cache()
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


@app.get("/api/stock/{symbol}", response_model=StockDetail)
async def get_stock_detail(symbol: str):
    print(f"Fetching stock detail for symbol: {symbol}")
    yf_symbol = symbol.upper()

    cached_stocks_data = await get_stock_cache()
    base_stock_data_dict = next((s for s in cached_stocks_data if s['symbol'] == yf_symbol), None)

    if not base_stock_data_dict:
        raise HTTPException(status_code=404, detail=f"Stock symbol {symbol} not found in cache.")

    base_stock_data = Stock(**base_stock_data_dict)

    historical_df = await get_live_stock_detail_data(yf_symbol)
    if historical_df is None:
        raise HTTPException(status_code=404, detail=f"Could not fetch live historical data for {symbol}.")

    historical_data_list = [
        HistoricalDataPoint(
            date=index.strftime('%Y-%m-%d'),
            open=row['Open'],
            high=row['High'],
            low=row['Low'],
            close=row['Close'],
            volume=row['Volume'],
            rsi=row.get('RSI'),
            macd=row.get('MACD'),
            macd_signal=row.get('MACD_Signal'),
            sma20=row.get('SMA20'),
            sma50=row.get('SMA50'),
            ema12=row.get('EMA12'),
            ema26=row.get('EMA26'),
            bb_upper=row.get('BB_upper'),
            bb_middle=row.get('BB_middle'),
            bb_lower=row.get('BB_lower'),
            stoch_k=row.get('STOCH_K'),
            stoch_d=row.get('STOCH_D'),
            sma200=row.get('SMA200'),
        )
        for index, row in historical_df.iterrows()
    ]

    response_data = StockDetail(
        **base_stock_data.model_dump(),
        historical_data=historical_data_list,
    )
    
    print(f"Returning stock detail for: {response_data.symbol}")
    return response_data

@app.post("/api/predict_from_image", response_model=ImagePredictionResponse)
async def predict_from_image(file: UploadFile = File(...)):
    try:
        image_data = await file.read()
        image = Image.open(io.BytesIO(image_data))

        try:
            extracted_text = pytesseract.image_to_string(image)
            print(f"OCR Extracted Text: {extracted_text}")
        except Exception as e:
            extracted_text = ""
            print(f"OCR failed: {e}")

        if not model:
            raise HTTPException(status_code=500, detail="Gemini model is not configured. Please set GOOGLE_API_KEY.")

        prompt = (
            "Analyze the attached stock chart image. "
            "Identify the stock symbol, and based on the technical patterns, "
            "predict the likely future price movement. "
            "Specifically, determine a suggested 'entry_price' and 'exit_price' for a trade. "
            "If you can identify any numerical values from the chart (e.g., current price, axis labels), "
            "consider them in your analysis. Here is some text extracted from the image by OCR: "
            f'\'{extracted_text}\'. ' 
            "Respond with only a JSON object containing four keys: "
            "'prediction', which should be either 'Long' or 'Short'; "
            "'entry_price', which should be a float representing the suggested entry price; "
            "'exit_price', which should be a float representing the suggested exit price; and "
            "'symbol', which should be the stock symbol found in the image. "
            "If any of these values cannot be determined, return null for that key. "
            "For example: {\"prediction\": \"Long\", \"entry_price\": 150.75, \"exit_price\": 160.00, \"symbol\": \"AAPL\"}"
        )
        response = model.generate_content([prompt, image])
        
        cleaned_text = response.text.strip().replace('```json', '').replace('```', '').strip()
        print(f"Cleaned text: {cleaned_text}")
        
        try:
            prediction_data = json.loads(cleaned_text)
            prediction = prediction_data.get("prediction")
            entry_price = prediction_data.get("entry_price")
            exit_price = prediction_data.get("exit_price")
            symbol = prediction_data.get("symbol")

            if prediction not in ["Long", "Short"]:
                raise ValueError("Invalid prediction value")

            return ImagePredictionResponse(
                prediction=prediction,
                entry_price=entry_price,
                exit_price=exit_price,
                symbol=symbol
            )

        except (json.JSONDecodeError, ValueError) as e:
            raise HTTPException(status_code=500, detail=f"Failed to parse prediction from model: {e}. Response was: {cleaned_text}")

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))