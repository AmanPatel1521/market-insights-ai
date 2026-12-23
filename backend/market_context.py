"""Causal benchmark features for NSE five-session forecasts."""

import pandas as pd

# Industry proxies, not a claim about exact index membership.
GROUPS = {
    "^NSEBANK": "AUBANK AXISBANK BANDHANBNK BANKBARODA BANKINDIA CANBK CENTRALBK CUB FEDERALBNK HDFCBANK ICICIBANK IDBI IDFCFIRSTB INDIANB INDUSINDBK KOTAKBANK MAHABANK PNB RBLBANK SBIN SOUTHBANK UCOBANK UJJIVANSFB UNIONBANK YESBANK",
    "^CNXIT": "COFORGE CYIENT FSL HCLTECH INFY KPITTECH LTTS MPHASIS OFSS PERSISTENT SONATSOFTW TATAELXSI TCS WIPRO ZENSARTECH",
    "^CNXPHARMA": "ALKEM AUROPHARMA BIOCON CIPLA DIVISLAB DRREDDY GLENMARK GRANULES IPCALAB LAURUSLABS LUPIN NATCOPHARM STAR SUNPHARMA SYNGENE TORNTPHARM ZYDUSLIFE",
    "^CNXMETAL": "APLAPOLLO HINDALCO HINDCOPPER HINDZINC JINDALSAW JINDALSTEL JSL JSWSTEEL NATIONALUM NMDC RATNAMANI SAIL TATASTEEL VEDL WELCORP",
    "^CNXAUTO": "APOLLOTYRE ASHOKLEY BAJAJ-AUTO BALKRISIND BHARATFORG BOSCHLTD CEATLTD EICHERMOT ENDURANCE ESCORTS EXIDEIND HEROMOTOCO JKTYRE M&M MARUTI MOTHERSON MRF MSUMI SUNDRMFAST TIINDIA TVSMOTOR",
    "^CNXENERGY": "ADANIENSOL ADANIGREEN ADANIPOWER ATGL BPCL CESC CHENNPETRO COALINDIA GAIL GUJENERGY HINDPETRO IGL INOXWIND IOC JSWENERGY MGL MRPL NHPC NTPC OIL ONGC POWERGRID RELIANCE SJVN SUZLON TATAPOWER TORNTPOWER",
    "^CNXFMCG": "BRITANNIA COLPAL DABUR GILLETTE GODREJCP HERITGFOOD HINDUNILVR ITC MARICO NESTLEIND PGHL RADICO TATACONSUM UBL UNITDSPR VBL",
    "^CNXINFRA": "ACC ADANIPORTS AMBUJACEM CONCOR DALBHARAT GMRAIRPORT GRASIM IRB KEC LT MANINFRA NBCC ORIENTCEM RAMCOCEM RITES RVNL SHREECEM ULTRACEMCO",
    "^CNXCONSUM": "AMBER ASIANPAINT BERGEPAINT BLUESTARCO CROMPTON DIXON DMART HAVELLS INDHOTEL JUBLFOOD PIDILITIND TITAN TRENT VGUARD VOLTAS WHIRLPOOL",
}

MARKET = "^NSEI"
SECTOR = {ticker + ".NS": index for index, tickers in GROUPS.items() for ticker in tickers.split()}


def benchmark_symbols(symbols):
    return sorted({index for symbol in symbols if symbol.endswith(".NS")
                   for index in (MARKET, SECTOR.get(symbol, MARKET))})


def attach_context(history: pd.DataFrame, symbol: str, benchmarks: pd.DataFrame) -> pd.DataFrame:
    """Compare the stock and benchmarks over exactly the same three sessions."""
    if not symbol.endswith(".NS") or history.empty or MARKET not in benchmarks:
        return history
    sector = SECTOR.get(symbol, MARKET)
    cols = ["Open", "High", "Low", "Close", "Volume"]
    sessions = history.dropna(subset=cols)
    sessions = sessions.loc[(sessions[cols[:4]] > 0).all(axis=1)].sort_index().index
    market = benchmarks[MARKET].reindex(sessions)
    industry = benchmarks.get(sector, benchmarks[MARKET]).reindex(sessions).fillna(market)
    context = (market.pct_change(3, fill_method=None) + industry.pct_change(3, fill_method=None)) / 2
    return history.assign(benchmark_move=context)
