"""Yahoo quote stream, independent of the five-minute model refresh."""

import asyncio
import base64
import json
import logging
import math
import ssl
import time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import certifi
from google.protobuf.message import DecodeError
from websockets.asyncio.client import connect
from yfinance.pricing_pb2 import PricingData

from financial_data_api import predicted_change_pct, signal_at_quote


logger = logging.getLogger(__name__)
STREAM_URL = "wss://streamer.finance.yahoo.com/?version=2"
INDIA = ZoneInfo("Asia/Kolkata")
NEW_YORK = ZoneInfo("America/New_York")


def subscription_groups(symbols):
    # Yahoo silently omitted later tickers on a single 192-symbol subscription.
    ordered = sorted(set(symbols))
    return [ordered[i:i + 100] for i in range(0, len(ordered), 100)]


def session_date(symbol, timestamp):
    zone = INDIA if symbol.endswith(".NS") else NEW_YORK if symbol == "GC=F" else timezone.utc
    return datetime.fromtimestamp(timestamp / 1000, zone).date().isoformat()


def valid_price(value):
    return math.isfinite(value) and value > 0


class QuoteBook:
    def __init__(self):
        self.latest = {}
        self.pending = set()

    def record(self, tick):
        symbol = tick.id
        previous = self.latest.get(symbol)
        if (not valid_price(tick.price) or not math.isfinite(tick.change)
                or tick.time <= 0 or tick.time > time.time() * 1000 + 60_000
                or (previous and tick.time < previous.time)):
            return
        if previous and previous == tick:
            return
        self.latest[symbol] = tick
        self.pending.add(symbol)

    def overlay(self, stock):
        tick = self.latest.get(stock["symbol"])
        if tick is None:
            return stock
        date = session_date(tick.id, tick.time)
        snapshot_date = stock.get("price_date") or ""
        # A delayed feed must not roll a newer daily snapshot back. Allow a
        # short overlap for quotes received while a batch starts downloading.
        if date < snapshot_date or (date == snapshot_date and
                tick.time + 60_000 < (stock.get("snapshot_time") or 0)):
            return stock
        previous_close = tick.previous_close
        if not valid_price(previous_close):
            if tick.change:
                previous_close = tick.price - tick.change
            elif date > snapshot_date:
                previous_close = stock["price"]
            else:
                previous_close = stock["price"] - stock["change"]
        if not valid_price(previous_close):
            return stock
        remaining = predicted_change_pct(tick.price, stock.get("predicted_price"))
        extra = stock.get("experimental_signal")
        if extra and signal_at_quote(extra, remaining, stock["experimental_cutoff"]) == "Hold":
            extra = None
        return {
            **stock, "price": tick.price, "change": tick.price - previous_close,
            "prediction": signal_at_quote(stock["prediction"], remaining),
            "experimental_signal": extra,
            "predicted_change_pct": remaining,
            "price_date": date, "quote_time": tick.time,
            "quote_open": tick.open_price if valid_price(tick.open_price) else None,
            "quote_high": tick.day_high if valid_price(tick.day_high) else None,
            "quote_low": tick.day_low if valid_price(tick.day_low) else None,
        }

    async def stream(self, symbols):
        # Keep certificate verification scoped to this socket, including on
        # Python installations without a system CA bundle.
        tls = ssl.create_default_context()
        tls.load_verify_locations(certifi.where())
        allowed = set(symbols)
        subscription = json.dumps({"subscribe": sorted(allowed)})
        delay = 1
        while True:
            try:
                async with connect(STREAM_URL, ssl=tls, close_timeout=3) as socket:
                    await socket.send(subscription)
                    last_quote = time.monotonic()
                    heartbeat = last_quote + 15
                    while True:
                        now = time.monotonic()
                        if now - last_quote >= 60:
                            raise TimeoutError("No quotes received for 60 seconds")
                        if now >= heartbeat:
                            await socket.send(subscription)
                            heartbeat = now + 15
                        try:
                            raw = await asyncio.wait_for(socket.recv(), timeout=heartbeat - now)
                        except asyncio.TimeoutError:
                            continue
                        try:
                            payload = json.loads(raw)["message"]
                            tick = PricingData.FromString(base64.b64decode(payload, validate=True))
                        except (KeyError, TypeError, ValueError, DecodeError):
                            continue
                        if tick.id in allowed:
                            self.record(tick)
                            last_quote = time.monotonic()
                            delay = 1
            except Exception as exc:
                logger.warning("Yahoo stream interrupted (%s), retrying in %ss", exc, delay)
                await asyncio.sleep(delay)
                delay = min(delay * 2, 60)
