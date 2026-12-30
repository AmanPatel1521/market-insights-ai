"""Walk forward through completed bars using the dashboard's price models."""

import argparse
from collections import Counter
from datetime import date

import pandas as pd
import yfinance as yf

from data_processing import NSE_MODEL, PREDICTION_HORIZON_DAYS, PriceModel, model_for_symbol, process_stock_data
from financial_data_api import CHART_PERIODS, chart_history, extract_symbol_history
from market_context import attach_context, benchmark_symbols
from timeframe_forecast import HORIZON, MIN_BARS, timeframe_forecast


DEFAULT_SYMBOLS = [
    "RELIANCE.NS", "HDFCBANK.NS", "INFY.NS", "TCS.NS", "ITC.NS", "SBIN.NS",
    "BTC-USD", "GC=F",
]
NSE_SAMPLE = DEFAULT_SYMBOLS[:6] + [
    "AXISBANK.NS", "BHARTIARTL.NS", "HINDUNILVR.NS", "TATASTEEL.NS", "MARUTI.NS", "HCLTECH.NS",
    "SUNPHARMA.NS", "ONGC.NS", "NTPC.NS", "BAJFINANCE.NS", "WIPRO.NS", "ICICIBANK.NS",
]
# Fixed before evaluating the blend; keep the set independent of dashboard edits.
NSE_HOLDOUT = [
    "ADANIENSOL.NS", "ADANIENT.NS", "APLAPOLLO.NS", "APOLLOHOSP.NS", "APOLLOTYRE.NS",
    "ASHOKLEY.NS", "ASIANPAINT.NS", "BAJAJFINSV.NS", "BAJAJHLDNG.NS", "BHEL.NS",
    "BPCL.NS", "BRITANNIA.NS", "CEATLTD.NS", "CENTRALBK.NS", "CIPLA.NS",
    "COLPAL.NS", "DABUR.NS", "DIVISLAB.NS", "DMART.NS", "FORTIS.NS",
    "GMRAIRPORT.NS", "GRANULES.NS", "GRSE.NS", "GUJENERGY.NS", "HAL.NS",
    "HUDCO.NS", "IDFCFIRSTB.NS", "IOC.NS", "IPCALAB.NS", "IRFC.NS",
    "JINDALSTEL.NS", "JSWSTEEL.NS", "JUBLFOOD.NS", "LALPATHLAB.NS", "LAURUSLABS.NS",
    "LUPIN.NS", "M&M.NS", "M&MFIN.NS", "MANINFRA.NS", "MARICO.NS",
    "METROPOLIS.NS", "MOTHERSON.NS", "MRF.NS", "MSUMI.NS", "MUTHOOTFIN.NS",
    "NARMADA.NS", "NATIONALUM.NS", "NESTLEIND.NS", "NMDC.NS", "PERSISTENT.NS",
    "POWERGRID.NS", "POWERINDIA.NS", "RADICO.NS", "RAINBOW.NS", "RATNAMANI.NS",
    "RBLBANK.NS", "RENUKA.NS", "RVNL.NS", "SJVN.NS", "STCINDIA.NS",
    "TITAN.NS", "TRENT.NS", "UBL.NS", "UJJIVANSFB.NS", "VEDL.NS",
    "VOLTAS.NS",
]


def walk_forward(history, periods, *, model: PriceModel = NSE_MODEL, as_of=None, daily=False):
    horizon = PREDICTION_HORIZON_DAYS
    bars = history.sort_index().dropna(subset=["Open", "High", "Low", "Close", "Volume"])
    bars = bars.loc[(bars[["Open", "High", "Low", "Close"]] > 0).all(axis=1)]
    # A rolling download may end with an incomplete day. For a historical
    # cutoff, the caller explicitly supplies the last completed day.
    bars = bars.iloc[:-1] if as_of is None else bars.loc[:str(as_of)]
    # Daily scoring uses the same span, but neighboring targets overlap.
    first = len(bars) - 1 - periods * horizon
    for origin in range(first, len(bars) - horizon, 1 if daily else horizon):
        if origin < 0:
            continue
        date = bars.index[origin]
        train = bars.loc[date - pd.DateOffset(years=2):date]
        result = process_stock_data(train, model=model)
        if not result or result[2] is None:
            continue
        features, signal, target, _ = result
        extra = features.attrs.get("experimental_signal") if features is not None else None
        price = bars["Close"].iloc[origin]
        end = origin + horizon
        actual = bars["Close"].iloc[end]
        yield {
            "origin": date, "end": bars.index[end], "signal": signal,
            "experimental": extra or signal,
            "predicted": (target / price - 1) * 100,
            "actual": (actual / price - 1) * 100,
        }


def timeframe_walk_forward(history, interval, periods):
    # Drop the provider's final, potentially unfinished bar on every timeframe.
    bars = history.iloc[:-1]
    first = len(bars) - 1 - periods * HORIZON
    for origin in range(first, len(bars) - HORIZON, HORIZON):
        if origin < MIN_BARS - 1:
            continue
        forecast = timeframe_forecast(bars.iloc[:origin + 1], interval)
        if not forecast:
            continue
        price = forecast["price"]
        end = origin + HORIZON
        yield {
            "origin": bars.index[origin], "end": bars.index[end],
            "signal": forecast["prediction"],
            "predicted": (forecast["predicted_price"] / price - 1) * 100,
            "actual": (bars["Close"].iloc[end] / price - 1) * 100,
        }


def run_timeframes(symbols, periods):
    print("Five non-overlapping bars per forecast. No live quotes, news or costs.", flush=True)
    missing = []
    for interval in CHART_PERIODS:
        rows = []
        for symbol in symbols:
            try:
                if interval == "1d":
                    history = yf.Ticker(symbol).history(period="5y", auto_adjust=False, actions=False, timeout=12)
                else:
                    history = chart_history(symbol, interval)
            except Exception as error:
                print(f"{symbol} {interval}: provider error: {error}")
                history = None
            if history is None or history.empty:
                missing.append((symbol, interval))
                continue
            if interval == "1d":
                sample = list(walk_forward(history, periods, model=model_for_symbol(symbol)))
            else:
                sample = list(timeframe_walk_forward(history, interval, periods))
            if not sample:
                missing.append((symbol, interval))
            rows.extend(sample)
        if rows:
            report(interval, rows)
            report_signals(rows)
            print("Sample spans", min(r["origin"].date() for r in rows), "to",
                  max(r["end"].date() for r in rows), "always up", sum(r["actual"] > 0 for r in rows),
                  "/", len(rows), flush=True)
        else:
            print(interval, "No forecasts could be evaluated.", flush=True)
    if missing:
        raise SystemExit(f"Unavailable symbol/interval pairs: {missing}")


def report(name, rows):
    active = [r for r in rows if r["signal"] != "Hold"]
    hits = sum(r["predicted"] * r["actual"] > 0 for r in rows)
    signal_hits = sum(r["predicted"] * r["actual"] > 0 for r in active)
    targets = sum(r["actual"] >= r["predicted"] if r["signal"].endswith("Buy")
                  else r["actual"] <= r["predicted"] for r in active)
    error = sum(abs(r["predicted"] - r["actual"]) for r in rows) / len(rows)
    baseline = sum(abs(r["actual"]) for r in rows) / len(rows)
    print(f"{name:14} direction {hits}/{len(rows)}  signal hits {signal_hits}/{len(active)}"
          f"  targets at close {targets}/{len(active)}"
          f"  MAE {error:.3f} pp  unchanged MAE {baseline:.3f} pp")


def report_signals(rows):
    print("Signals", dict(Counter(r["signal"] for r in rows)))
    for side in ("Buy", "Sell"):
        signals = [r for r in rows if r["signal"].endswith(side)]
        hits = sum(r["actual"] > 0 if side == "Buy" else r["actual"] < 0 for r in signals)
        print(f"{side} hits {hits}/{len(signals)}" if signals else f"{side}: no calls")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("symbols", nargs="*")
    sample_group = parser.add_mutually_exclusive_group()
    sample_group.add_argument("--nse", action="store_true", help="Use the 18-stock NSE comparison sample")
    sample_group.add_argument("--holdout", action="store_true", help="Use the fixed 66-stock NSE evaluation set")
    sample_group.add_argument("--dashboard", action="store_true", help="Use all tracked NSE stocks")
    parser.add_argument("--as-of", type=date.fromisoformat, help="Last completed session (YYYY-MM-DD)")
    parser.add_argument("--periods", type=int, default=12, choices=range(1, 101), metavar="1-100")
    parser.add_argument("--daily", action="store_true", help="Score every possible start in the same span (overlapping)")
    parser.add_argument("--timeframes", action="store_true", help="Test all chart intervals on rolling provider history")
    compare = parser.add_mutually_exclusive_group()
    compare.add_argument("--compare", dest="baseline", action="store_const", const="forest",
                         help="Compare to the original forest")
    compare.add_argument("--previous", dest="baseline", action="store_const", const="calibrated",
                         help="Compare to the older calibrated forest")
    compare.add_argument("--swing", dest="baseline", action="store_const", const="swing",
                         help="Compare to the preceding ten-session reversal model")
    compare.add_argument("--experimental", action="store_true", help="Compare the optional NSE signals to standard signals")
    args = parser.parse_args()
    if args.as_of and args.as_of >= date.today():
        parser.error("Use a completed historical date before today")
    if (args.nse or args.holdout or args.dashboard) and args.symbols:
        parser.error("Supply a sample option or a list of symbols, not both")
    requested = args.symbols or DEFAULT_SYMBOLS
    if args.nse or args.holdout:
        requested = NSE_SAMPLE if args.nse else NSE_HOLDOUT
    if args.dashboard:
        from main import active_stock_names
        requested = [s for s in active_stock_names() if s.endswith(".NS")]
    symbols = list(dict.fromkeys(s.upper() for s in requested))
    if args.timeframes:
        if args.daily or args.as_of or args.baseline or args.experimental:
            parser.error("--timeframes uses current history and non-overlapping origins without daily comparisons")
        return run_timeframes(symbols, args.periods)
    window = {"period": "5y"}
    if args.as_of:
        cutoff = pd.Timestamp(args.as_of)
        window = {"start": cutoff - pd.DateOffset(years=5), "end": cutoff + pd.Timedelta(days=1)}
    indices = benchmark_symbols(symbols) if args.experimental else []
    requested = symbols + indices
    data = yf.download(requested, **window, group_by="ticker", auto_adjust=False, progress=False)
    benchmarks = pd.DataFrame({
        index: extract_symbol_history(data, index, len(requested)).get("Close")
        for index in indices
    }, index=data.index)
    rows = []
    baseline = []
    print(f"{PREDICTION_HORIZON_DAYS}-session forecasts, no news or trading costs")
    expected = args.periods
    if args.daily:
        expected = (args.periods - 1) * PREDICTION_HORIZON_DAYS + 1
        print("Daily origins: adjacent forecasts overlap and are not independent.")
    options = dict(periods=args.periods, as_of=args.as_of, daily=args.daily)
    for symbol in symbols:
        history = extract_symbol_history(data, symbol, len(requested))
        if args.experimental:
            history = attach_context(history, symbol, benchmarks)
        is_stock = symbol.endswith(".NS")
        current = model_for_symbol(symbol)
        sample = list(walk_forward(history, model=current, **options)) if not history.empty else []
        if args.baseline and is_stock and not history.empty:
            old = list(walk_forward(history, model=args.baseline, **options))
            if [r["origin"] for r in old] != [r["origin"] for r in sample]:
                raise ValueError(f"Forecast dates do not match for {symbol}")
        else:
            old = sample
        if sample:
            if args.baseline:
                baseline.extend(old)
                report(symbol + " old", old)
            report(symbol, sample)
            rows.extend(sample)
        if len(sample) < expected:
            print(f"{symbol}: skipped {expected - len(sample)} unavailable forecasts")
    if not rows:
        raise SystemExit("No forecasts could be evaluated.")
    if baseline:
        report(args.baseline.title(), baseline)
        report_signals(baseline)
    report("Current", rows)
    print(f"Always up: {sum(r['actual'] > 0 for r in rows)}/{len(rows)}")
    print("Sample spans", min(r["origin"] for r in rows).date(), "to", max(r["end"] for r in rows).date())
    report_signals(rows)
    if args.experimental:
        expanded = [dict(row, signal=row["experimental"]) for row in rows]
        report("Experimental", expanded)
        report_signals(expanded)


if __name__ == "__main__":
    main()
