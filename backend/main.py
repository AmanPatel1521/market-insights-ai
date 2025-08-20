from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Optional
from PIL import Image
import io
import google.generativeai as genai
import json
import os
import numpy as np
from database import create_tables, get_processed_stocks_from_db, get_stock_historical_data_from_db
from apscheduler.schedulers.background import BackgroundScheduler
from financial_data_api import get_multiple_daily_prices
import pytesseract

# Configure the generative AI model
genai.configure(api_key=os.environ.get("GOOGLE_AI_API_KEY")) # Replace with your API key
model = genai.GenerativeModel('gemini-1.5-flash')

app = FastAPI()

scheduler = BackgroundScheduler()

def update_all_stocks_job():
    print("INFO: Running scheduled stock data update...")
    get_multiple_daily_prices(STOCK_NAMES)
    print("INFO: Scheduled stock data update complete.")

# CORS Middleware
origins = ["http://localhost:3000", "https://market-insights-ai.vercel.app"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
def on_startup():
    # This will create the tables with the new indicator columns
    create_tables()
    scheduler.add_job(update_all_stocks_job, 'interval', minutes=10) # Schedule to run every 10 minutes
    scheduler.start()
    print("INFO: APScheduler started. Stock data updates scheduled.")

@app.on_event("shutdown")
def on_shutdown():
    scheduler.shutdown()
    print("INFO: APScheduler shut down.")

# Pydantic Models
class Stock(BaseModel):
    symbol: str
    name: str
    price: float
    change: float
    prediction: str
    predicted_price: Optional[float] = None
    predicted_date: Optional[str] = None

class HistoricalDataPoint(BaseModel):
    date: str
    open: float
    high: float
    low: float
    close: float
    volume: float
    rsi: Optional[float] = None
    macd: Optional[float] = None
    macd_signal: Optional[float] = None
    sma20: Optional[float] = None
    sma50: Optional[float] = None
    ema12: Optional[float] = None
    ema26: Optional[float] = None
    bb_upper: Optional[float] = None
    bb_middle: Optional[float] = None
    bb_lower: Optional[float] = None
    stoch_k: Optional[float] = None
    stoch_d: Optional[float] = None
    sma200: Optional[float] = None

class StockDetail(Stock):
    historical_data: List[HistoricalDataPoint]

class ImagePredictionResponse(BaseModel):
    prediction: str
    entry_price: Optional[float] = None
    exit_price: Optional[float] = None
    symbol: Optional[str] = None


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
    "SYNGENE.BO": "Syngene International Ltd (BOM)",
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
    "AMBUJACEM.BO": "Ambuja Cements Ltd (BOM)",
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
    "ADANIGAS.BO": "Adani Total Gas Ltd (BOM)",
}

@app.get("/api/health")
def health_check():
    return {"status": "ok"}

@app.get("/api/top-10-stocks", response_model=List[Stock])
def get_top_10_stocks(min_price: Optional[float] = None, max_price: Optional[float] = None):
    

    # Fetch data directly from the database
    db_stocks_data = get_processed_stocks_from_db()
    
    processed_stocks: List[Stock] = []

    for stock_data in db_stocks_data:
        # Apply price filtering
        if (min_price is None or stock_data["price"] >= min_price) and \
           (max_price is None or stock_data["price"] <= max_price):
            
            processed_stocks.append(
                Stock(
                    symbol=stock_data["symbol"],
                    name=STOCK_NAMES.get(stock_data["symbol"], stock_data["name"]),
                    price=stock_data["price"],
                    change=stock_data["change"],
                    prediction=stock_data["prediction"],
                    predicted_price=stock_data["predicted_price"],
                    predicted_date=stock_data["predicted_date"],
                )
            )

    # Sort and return the top 10
    prediction_order = {"Strong Buy": 5, "Buy": 4, "Hold": 3, "Sell": 2, "Strong Sell": 1}
    processed_stocks.sort(key=lambda x: prediction_order.get(x.prediction, 0), reverse=True)
    return processed_stocks[:10]

from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Optional
from PIL import Image
import io
import google.generativeai as genai
import json
import os
import numpy as np
from database import create_tables, get_processed_stocks_from_db, get_stock_historical_data_from_db
from apscheduler.schedulers.background import BackgroundScheduler
from financial_data_api import get_multiple_daily_prices
import pytesseract
from thefuzz import fuzz

# Configure the generative AI model
genai.configure(api_key=os.environ.get("GOOGLE_AI_API_KEY")) # Replace with your API key
model = genai.GenerativeModel('gemini-1.5-flash')

app = FastAPI()

scheduler = BackgroundScheduler()

def update_all_stocks_job():
    print("INFO: Running scheduled stock data update...")
    get_multiple_daily_prices(STOCK_NAMES)
    print("INFO: Scheduled stock data update complete.")

# CORS Middleware
origins = ["http://localhost:3000", "https://market-insights-ai.vercel.app"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
def on_startup():
    # This will create the tables with the new indicator columns
    create_tables()
    scheduler.add_job(update_all_stocks_job, 'interval', minutes=10) # Schedule to run every 10 minutes
    scheduler.start()
    print("INFO: APScheduler started. Stock data updates scheduled.")

@app.on_event("shutdown")
def on_shutdown():
    scheduler.shutdown()
    print("INFO: APScheduler shut down.")

# Pydantic Models
class Stock(BaseModel):
    symbol: str
    name: str
    price: float
    change: float
    prediction: str
    predicted_price: Optional[float] = None
    predicted_date: Optional[str] = None

class HistoricalDataPoint(BaseModel):
    date: str
    open: float
    high: float
    low: float
    close: float
    volume: float
    rsi: Optional[float] = None
    macd: Optional[float] = None
    macd_signal: Optional[float] = None
    sma20: Optional[float] = None
    sma50: Optional[float] = None
    ema12: Optional[float] = None
    ema26: Optional[float] = None
    bb_upper: Optional[float] = None
    bb_middle: Optional[float] = None
    bb_lower: Optional[float] = None
    stoch_k: Optional[float] = None
    stoch_d: Optional[float] = None
    sma200: Optional[float] = None

class StockDetail(Stock):
    historical_data: List[HistoricalDataPoint]

class ImagePredictionResponse(BaseModel):
    prediction: str
    entry_price: Optional[float] = None
    exit_price: Optional[float] = None
    symbol: Optional[str] = None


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
    "SYNGENE.BO": "Syngene International Ltd (BOM)",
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
    "AMBUJACEM.BO": "Ambuja Cements Ltd (BOM)",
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
    "ADANIGAS.BO": "Adani Total Gas Ltd (BOM)",
}

@app.get("/api/health")
def health_check():
    return {"status": "ok"}

@app.get("/api/top-10-stocks", response_model=List[Stock])
def get_top_10_stocks(min_price: Optional[float] = None, max_price: Optional[float] = None):

    # Fetch data directly from the database
    db_stocks_data = get_processed_stocks_from_db()
    
    processed_stocks: List[Stock] = []

    for stock_data in db_stocks_data:
        # Apply price filtering
        if (min_price is None or stock_data["price"] >= min_price) and \
           (max_price is None or stock_data["price"] <= max_price):
            
            processed_stocks.append(
                Stock(
                    symbol=stock_data["symbol"],
                    name=STOCK_NAMES.get(stock_data["symbol"], stock_data["name"]),
                    price=stock_data["price"],
                    change=stock_data["change"],
                    prediction=stock_data["prediction"],
                    predicted_price=stock_data["predicted_price"],
                    predicted_date=stock_data["predicted_date"],
                )
            )

    # Sort and return the top 10
    prediction_order = {"Strong Buy": 5, "Buy": 4, "Hold": 3, "Sell": 2, "Strong Sell": 1}
    processed_stocks.sort(key=lambda x: prediction_order.get(x.prediction, 0), reverse=True)
    return processed_stocks[:10]

@app.get("/api/search-stocks", response_model=List[Stock])
def search_stocks(query: str):
    all_stocks = get_processed_stocks_from_db()
    search_results = []
    for stock_data in all_stocks:
        symbol = stock_data["symbol"]
        name = STOCK_NAMES.get(symbol, stock_data["name"])
        if query.lower() in name.lower() or query.lower() in symbol.lower():
            search_results.append(
                Stock(
                    symbol=symbol,
                    name=name,
                    price=stock_data["price"],
                    change=stock_data["change"],
                    prediction=stock_data["prediction"],
                    predicted_price=stock_data["predicted_price"],
                    predicted_date=stock_data["predicted_date"],
                )
            )
    return search_results


@app.get("/api/stock/{symbol}", response_model=StockDetail)
def get_stock_detail(symbol: str):
    print(f"Fetching stock detail for symbol: {symbol}")
    yf_symbol = symbol.upper()

    # Trigger an update for the specific stock
    get_multiple_daily_prices({yf_symbol: STOCK_NAMES.get(yf_symbol, yf_symbol)})
    
    # Get latest stock data and prediction
    stock_data_list = get_processed_stocks_from_db(symbol=yf_symbol)
    print(f"Found {len(stock_data_list)} stocks in DB for symbol {yf_symbol}")
    if not stock_data_list:
        raise HTTPException(status_code=404, detail=f"Stock symbol {symbol} not found or data not processed.")
    stock_data = stock_data_list[0]
    print(f"Stock data from DB: {stock_data}")

    # Get historical data
    historical_data_list = get_stock_historical_data_from_db(yf_symbol)
    if not historical_data_list:
        raise HTTPException(status_code=404, detail=f"Historical data for {symbol} not found.")

    change = 0.0
    if len(historical_data_list) >= 2:
        latest_price = historical_data_list[-1]['close']
        previous_price = historical_data_list[-2]['close']
        if latest_price is not None and previous_price is not None:
            change = latest_price - previous_price

    response_data = StockDetail(
        symbol=stock_data["symbol"],
        name=stock_data["name"],
        price=stock_data["price"],
        change=change,
        prediction=stock_data["prediction"],
        predicted_price=stock_data["predicted_price"],
        predicted_date=stock_data["predicted_date"],
        historical_data=historical_data_list,
    )
    print(f"Returning stock detail: {response_data.symbol}")
    return response_data

@app.post("/api/predict-from-image", response_model=ImagePredictionResponse)
async def predict_from_image(file: UploadFile = File(...)):
    try:
        image_data = await file.read()
        image = Image.open(io.BytesIO(image_data))

        # Perform OCR to extract text from the image
        try:
            extracted_text = pytesseract.image_to_string(image)
            print(f"OCR Extracted Text: {extracted_text}")
        except Exception as e:
            extracted_text = ""
            print(f"OCR failed: {e}")

        # Use Gemini to analyze the image with more specific instructions
        prompt = (
            "Analyze the attached stock chart image. "
            "Identify the stock symbol, and based on the technical patterns, "
            "predict the likely future price movement. "
            "Specifically, determine a suggested 'entry_price' and 'exit_price' for a trade. "
            "If you can identify any numerical values from the chart (e.g., current price, axis labels), "
            "consider them in your analysis. Here is some text extracted from the image by OCR: "
            f'"{extracted_text}". '
            "Respond with only a JSON object containing four keys: "
            "'prediction', which should be either 'Long' or 'Short'; "
            "'entry_price', which should be a float representing the suggested entry price; "
            "'exit_price', which should be a float representing the suggested exit price; and "
            "'symbol', which should be the stock symbol found in the image. "
            "If any of these values cannot be determined, return null for that key. "
            "For example: {\"prediction\": \"Long\", \"entry_price\": 150.75, \"exit_price\": 160.00, \"symbol\": \"AAPL\"}"
        )
        response = model.generate_content([prompt, image])
        
        # Clean up the response to get a valid JSON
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




@app.get("/api/stock/{symbol}", response_model=StockDetail)
def get_stock_detail(symbol: str):
    print(f"Fetching stock detail for symbol: {symbol}")
    yf_symbol = symbol.upper()

    # Trigger an update for the specific stock
    get_multiple_daily_prices({yf_symbol: STOCK_NAMES.get(yf_symbol, yf_symbol)})
    
    # Get latest stock data and prediction
    stock_data_list = get_processed_stocks_from_db(symbol=yf_symbol)
    print(f"Found {len(stock_data_list)} stocks in DB for symbol {yf_symbol}")
    if not stock_data_list:
        raise HTTPException(status_code=404, detail=f"Stock symbol {symbol} not found or data not processed.")
    stock_data = stock_data_list[0]
    print(f"Stock data from DB: {stock_data}")

    # Get historical data
    historical_data_list = get_stock_historical_data_from_db(yf_symbol)
    if not historical_data_list:
        raise HTTPException(status_code=404, detail=f"Historical data for {symbol} not found.")

    change = 0.0
    if len(historical_data_list) >= 2:
        latest_price = historical_data_list[-1]['close']
        previous_price = historical_data_list[-2]['close']
        if latest_price is not None and previous_price is not None:
            change = latest_price - previous_price

    response_data = StockDetail(
        symbol=stock_data["symbol"],
        name=stock_data["name"],
        price=stock_data["price"],
        change=change,
        prediction=stock_data["prediction"],
        predicted_price=stock_data["predicted_price"],
        predicted_date=stock_data["predicted_date"],
        historical_data=historical_data_list,
    )
    print(f"Returning stock detail: {response_data.symbol}")
    return response_data

@app.post("/api/predict-from-image", response_model=ImagePredictionResponse)
async def predict_from_image(file: UploadFile = File(...)):
    try:
        image_data = await file.read()
        image = Image.open(io.BytesIO(image_data))

        # Perform OCR to extract text from the image
        try:
            extracted_text = pytesseract.image_to_string(image)
            print(f"OCR Extracted Text: {extracted_text}")
        except Exception as e:
            extracted_text = ""
            print(f"OCR failed: {e}")

        # Use Gemini to analyze the image with more specific instructions
        prompt = (
            "Analyze the attached stock chart image. "
            "Identify the stock symbol, and based on the technical patterns, "
            "predict the likely future price movement. "
            "Specifically, determine a suggested 'entry_price' and 'exit_price' for a trade. "
            "If you can identify any numerical values from the chart (e.g., current price, axis labels), "
            "consider them in your analysis. Here is some text extracted from the image by OCR: "
            f'"{extracted_text}". ' 
            "Respond with only a JSON object containing four keys: "
            "'prediction', which should be either 'Long' or 'Short'; "
            "'entry_price', which should be a float representing the suggested entry price; "
            "'exit_price', which should be a float representing the suggested exit price; and "
            "'symbol', which should be the stock symbol found in the image. "
            "If any of these values cannot be determined, return null for that key. "
            "For example: {\"prediction\": \"Long\", \"entry_price\": 150.75, \"exit_price\": 160.00, \"symbol\": \"AAPL\"}"
        )
        response = model.generate_content([prompt, image])
        
        # Clean up the response to get a valid JSON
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
