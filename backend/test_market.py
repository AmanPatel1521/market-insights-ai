import asyncio
import base64
import io
import json
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

import pandas as pd
import requests
from fastapi import HTTPException, UploadFile
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from google.genai.errors import ClientError
from yfinance.pricing_pb2 import PricingData

import main
import chart_analysis
from backtest import NSE_HOLDOUT, NSE_SAMPLE, walk_forward
from data_processing import blended_return, calibrated_return, model_for_symbol, predict_price, signal_threshold, swing_return
from financial_data_api import _nse_closes, complete_latest_bar
from market_context import attach_context, benchmark_symbols
from market_stream import QuoteBook, session_date, subscription_groups
from news_sentiment import NewsItem, _fetch_feed, evaluate_news_signal


class NewsTests(unittest.TestCase):
    @patch("news_sentiment.requests.get")
    def test_unescaped_ampersand_in_rss(self, get):
        get.return_value.content = b"<rss><item><title>Wire & cable</title></item></rss>"
        items = _fetch_feed("Test", "https://example.test", 30)
        self.assertEqual([item.title for item in items], ["Wire & cable"])

    def test_shared_words_and_syndicated_headlines_do_not_inflate_news(self):
        items = [
            NewsItem("A", "Adani Power falls", "", ""),
            NewsItem("A", "Hitachi Energy profit falls", "", ""),
            NewsItem("B", "Hitachi Energy profit falls", "", ""),
        ]
        names = main.active_stock_names()
        for ticker, matches in [("POWERGRID.NS", 0), ("POWERINDIA.NS", 1), ("ADANIPOWER.NS", 1)]:
            news = evaluate_news_signal(ticker, names[ticker], items)
            self.assertEqual((news.matches, news.score), (matches, -matches))

    def test_sentiment_does_not_count_parts_of_words(self):
        item = NewsItem("A", "Infosys beats estimates", "Revenue reported", "")
        news = evaluate_news_signal("INFY.NS", "Infosys Ltd", [item])
        self.assertEqual(news.score, 1)


class QuoteTests(unittest.IsolatedAsyncioTestCase):
    def test_large_subscriptions_are_split_without_losing_symbols(self):
        symbols = [f"S{i}.NS" for i in range(192)]
        groups = subscription_groups(symbols)
        self.assertEqual([len(group) for group in groups], [100, 92])
        self.assertCountEqual([symbol for group in groups for symbol in group], symbols)

    def setUp(self):
        self.book = QuoteBook()
        self.stamp = 1704110400000
        self.row = dict(symbol="TEST.NS", price=100, change=2, price_date="2024-01-01",
                        prediction="Buy", predicted_price=105, snapshot_time=self.stamp)

    def test_tick_reprices_without_retraining(self):
        self.book.record(PricingData(id="TEST.NS", price=101, time=self.stamp, change=3))
        updated = self.book.overlay(self.row)
        self.assertEqual(updated["change"], 3)
        self.assertEqual(updated["price"], 101)
        self.assertEqual(updated["prediction"], "Buy")
        self.assertEqual(updated["predicted_price"], 105)
        self.assertAlmostEqual(updated["predicted_change_pct"], 400 / 101)
        self.assertEqual(self.row["price"], 100)
        self.assertEqual(self.book.overlay(dict(self.row, predicted_price=110))["predicted_price"], 110)
        self.assertEqual(self.book.overlay(dict(self.row, snapshot_time=self.stamp + 300000))["price"], 100)

    def test_quotes_can_weaken_but_never_reverse_or_promote_signals(self):
        self.book.record(PricingData(id="TEST.NS", price=100, time=self.stamp))
        for initial, target, expected in [
            ("Strong Buy", 102, "Buy"), ("Buy", 101, "Hold"),
            ("Strong Sell", 98, "Sell"), ("Sell", 101, "Hold"),
            ("Strong Buy", 99, "Hold"), ("Hold", 107, "Hold"),
            ("Sell", 95, "Sell"), ("Strong Sell", 97, "Strong Sell"),
        ]:
            with self.subTest(initial=initial, target=target):
                snapshot = dict(self.row, prediction=initial, predicted_price=target)
                self.assertEqual(self.book.overlay(snapshot)["prediction"], expected)
                self.assertEqual(snapshot["prediction"], initial)

    def test_live_quote_retires_only_the_experimental_call(self):
        for price, expected in [(100, "Buy"), (101, None), (103, None)]:
            stock = dict(self.row, prediction="Hold", predicted_price=101.1,
                         experimental_signal="Buy", experimental_cutoff=1.0)
            self.book.record(PricingData(id="TEST.NS", price=price, time=self.stamp))
            updated = self.book.overlay(stock)
            self.assertEqual(updated["prediction"], "Hold")
            self.assertEqual(updated["experimental_signal"], expected)

    def test_bad_or_older_ticks_do_not_replace_current_price(self):
        self.book.record(PricingData(id="TEST.NS", price=103, time=self.stamp))
        for price, offset in [(0, 2), (float("nan"), 3), (50, -1), (float("inf"), 4)]:
            self.book.record(PricingData(id="TEST.NS", price=price, time=self.stamp + offset))
        updated = self.book.overlay(self.row)
        self.assertEqual(updated["price"], 103)
        self.assertEqual(updated["change"], 5)
        self.assertEqual(self.book.pending, {"TEST.NS"})

    def test_session_rollover_and_snapshot_fallback(self):
        self.assertIs(self.book.overlay(self.row), self.row)
        instant = int(pd.Timestamp("2024-01-01 20:00:00+00:00").timestamp() * 1000)
        self.assertEqual(session_date("BTC-USD", instant), "2024-01-01")
        self.book.record(PricingData(id="TEST.NS", price=101, time=instant))
        self.assertEqual(self.book.overlay(self.row)["price_date"], "2024-01-02")
        self.assertEqual(self.book.overlay(self.row)["change"], 1)
        newer = dict(self.row, price_date="2024-01-03")
        self.assertIs(self.book.overlay(newer), newer)

    async def test_reconnect_resubscribes_and_ignores_bad_messages(self):
        tick = PricingData(id="TEST.NS", price=104, time=self.stamp)
        message = json.dumps({"message": base64.b64encode(tick.SerializeToString()).decode()})
        socket = AsyncMock()
        socket.recv.side_effect = [OSError("closed"), "bad json", message, asyncio.CancelledError()]
        connection = MagicMock()
        connection.__aenter__.return_value = socket
        with patch("market_stream.connect", return_value=connection) as connect, \
                patch("market_stream.asyncio.sleep", new_callable=AsyncMock), \
                self.assertLogs("market_stream", level="WARNING"), \
                self.assertRaises(asyncio.CancelledError):
            await self.book.stream(["TEST.NS"])
        self.assertEqual(connect.call_count, 2)
        self.assertEqual(socket.send.await_count, 2)
        self.assertEqual(self.book.overlay(self.row)["price"], 104)


class SessionCloseTests(unittest.TestCase):
    def setUp(self):
        _nse_closes.cache_clear()
        self.addCleanup(_nse_closes.cache_clear)
        self.frame = pd.DataFrame(
            {"Open": [100., 103.], "High": [105., 109.], "Low": [98., 101.],
             "Close": [102., None], "Volume": [200, 500]},
            index=pd.date_range("2025-01-06", periods=2),
        )
        self.header = b"SYMBOL, SERIES, DATE1, LAST_PRICE, CLOSE_PRICE\n"

    @patch("financial_data_api.requests.get")
    def test_only_a_matching_close_is_reused(self, get):
        get.return_value.content = self.header + (
            b"TEST, EQ, 07-Jan-2025, 107, 106\nNEXT, EQ, 07-Jan-2025, 105, 101\n"
        )
        data = self.frame.reindex(pd.date_range("2025-01-06", periods=3))
        data.loc[data.index[1], "Low"] = 101.00004
        for symbol, price in [("TEST.NS", 106), ("NEXT.NS", 101)]:
            fixed = complete_latest_bar(symbol, data)
            self.assertEqual(fixed.Close.iloc[1], price)
            self.assertTrue(pd.isna(fixed.Close.iloc[2]))
            self.assertTrue(pd.isna(data.Close.iloc[1]))
        get.assert_called_once()
        self.assertTrue(get.call_args.args[0].endswith("sec_bhavdata_full_07012025.csv"))

    @patch("financial_data_api.requests.get")
    def test_incomplete_or_unrelated_prices_never_replace_the_last_close(self, get):
        self.assertIs(complete_latest_bar("BTC-USD", self.frame), self.frame)
        complete_latest_bar("TEST.NS", self.frame.iloc[:1])
        get.assert_not_called()
        for line in [b"TEST, EQ, 06-Jan-2025, 107, 106", b"TEST, BE, 07-Jan-2025, 107, 106",
                     b"TEST, EQ, 07-Jan-2025, 107, 115", b"XYZ, EQ, 07-Jan-2025, 107, 106",
                     b"TEST, EQ, 07-Jan-2025, 107, 106\n" * 2]:
            with self.subTest(line=line):
                _nse_closes.cache_clear()
                get.return_value.content = self.header + line
                self.assertIs(complete_latest_bar("TEST.NS", self.frame), self.frame)

    @patch("financial_data_api.requests.get", side_effect=requests.Timeout)
    def test_exchange_outage_is_cached_for_one_refresh_only(self, get):
        with patch("financial_data_api.time.time", return_value=600), self.assertLogs("financial_data_api"):
            for symbol in ("TEST.NS", "NEXT.NS"):
                self.assertIs(complete_latest_bar(symbol, self.frame), self.frame)
        get.assert_called_once()
        with patch("financial_data_api.time.time", return_value=900), self.assertLogs("financial_data_api"):
            self.assertIs(complete_latest_bar("TEST.NS", self.frame), self.frame)
        self.assertEqual(get.call_count, 2)


class ChartIntervalTests(unittest.IsolatedAsyncioTestCase):
    @patch("main.chart_history")
    async def test_chart_rejects_unknown_symbol_or_interval_before_fetch(self, fetch):
        for symbol, interval, code in [("UNKNOWN.NS", "5m", 404), ("INFY", "2s", 422)]:
            with self.assertRaises(HTTPException) as exc:
                await main.get_chart(symbol, interval)
            self.assertEqual(exc.exception.status_code, code)
        fetch.assert_not_called()

    @patch("financial_data_api.yf.Ticker")
    async def test_intraday_timestamps_are_unique_ordered_and_zoned(self, ticker):
        times = pd.date_range("2026-01-05 09:15", periods=2, freq="5min", tz="Asia/Kolkata")
        ticker.return_value.history.return_value = pd.DataFrame(
            dict(Open=100, High=103, Low=99, Close=[101, 100, 102], Volume=12),
            index=times[[1, 0, 1]])
        rows = await main.get_chart("INFY", "5m")
        ticker.assert_called_once_with("INFY.NS")
        self.assertEqual(ticker.return_value.history.call_args.kwargs["interval"], "5m")
        self.assertEqual([row.date for row in rows], [t.isoformat() for t in times])
        self.assertEqual(rows[-1].close, 102)

    @patch("financial_data_api.yf.Ticker")
    async def test_nse_half_hour_starts_at_open_and_preserves_short_final_bar(self, ticker):
        times = pd.to_datetime(["2026-01-05 09:15", "2026-01-05 09:30", "2026-01-05 15:15",
                                "2026-01-06 09:15"]).tz_localize("Asia/Kolkata")
        ticker.return_value.history.return_value = pd.DataFrame(
            dict(Open=[100, 102, 99, 100], High=[103, 104, 101, 101], Low=[99, 100, 98, 99],
                 Close=[102, 103, 100, 101], Volume=[12, 8, 5, 9]), index=times)
        rows = await main.get_chart("INFY", "30m")
        self.assertEqual(ticker.return_value.history.call_args.kwargs["interval"], "15m")
        self.assertEqual([row.date for row in rows], [t.isoformat() for t in times[[0, 2, 3]]])
        bar = rows[0]
        self.assertEqual((bar.open, bar.high, bar.low, bar.close, bar.volume), (100, 104, 99, 103, 20))
        self.assertEqual(rows[1].volume, 5)

    @patch("main.chart_history", return_value=None)
    async def test_unavailable_chart_is_not_replaced_with_daily_data(self, fetch):
        with self.assertRaises(HTTPException) as exc:
            await main.get_chart("XAUUSD", "1h")
        self.assertEqual(exc.exception.status_code, 503)
        fetch.assert_called_once_with("GC=F", "1h")


class RefreshTests(unittest.IsolatedAsyncioTestCase):
    @patch("main.scheduler")
    @patch("main.get_stock_cache", return_value=[])
    @patch("main.get_multiple_daily_prices")
    async def test_cold_instance_only_fetches_known_symbols(self, fetch, cache, scheduler):
        scheduler.running = True
        stock = main.Stock(symbol="INFY.NS", name="Infosys Ltd", price=100, change=0, prediction="Hold")
        fetch.return_value = {stock.symbol: stock}
        self.assertIsNone(await main.stock_for_request("UNKNOWN.NS"))
        fetch.assert_not_awaited()
        self.assertEqual(await main.stock_for_request(stock.symbol), stock.model_dump())
        cache.return_value = [stock.model_dump()]
        self.assertEqual(await main.stock_for_request(stock.symbol), stock.model_dump())
        fetch.assert_awaited_once_with({stock.symbol: main.active_stock_names()[stock.symbol]})

    @patch("main.redis_pool", None)
    @patch("main.stock_data_cache", {"data": []})
    @patch("main.active_stock_names", return_value={"RELIANCE.NS": "Reliance", "ACC.NS": "ACC"})
    @patch("main.get_multiple_daily_prices", new_callable=AsyncMock)
    @patch("main.asyncio.sleep", new_callable=AsyncMock)
    @patch("main.manager.broadcast", new_callable=AsyncMock)
    async def test_startup_publishes_early_and_refresh_keeps_missing_stocks(self, broadcast, sleep, fetch, names):
        rows = {sym: main.Stock(symbol=sym, name=name, price=100, change=0, prediction="Hold")
                for sym, name in names.return_value.items()}
        fetch.side_effect = [{"RELIANCE.NS": rows["RELIANCE.NS"]}, {"ACC.NS": rows["ACC.NS"]},
                             {"ACC.NS": rows["ACC.NS"]}]
        await main.update_all_stocks_job()
        await main.update_all_stocks_job()
        messages = [json.loads(call.args[0]) for call in broadcast.await_args_list]
        self.assertEqual([len(msg) for msg in messages], [1, 2, 2])
        self.assertEqual(messages[0][0]["symbol"], "RELIANCE.NS")
        self.assertCountEqual([r["symbol"] for r in messages[-1]], rows)


class BacktestTests(unittest.TestCase):
    def test_context_uses_only_stock_sessions_through_the_origin(self):
        dates = pd.bdate_range("2024-01-01", periods=6)
        bars = pd.DataFrame(dict(Open=100., High=101., Low=99., Close=100., Volume=100), index=dates)
        indices = pd.DataFrame({"^NSEI": [100, 100, 100, 101, 101, 110],
                                "^NSEBANK": [100, 100, 100, 102, 102, 120]}, index=dates)
        self.assertCountEqual(benchmark_symbols(["BTC-USD", "SBIN.NS", "GC=F"]), ["^NSEI", "^NSEBANK"])
        self.assertAlmostEqual(attach_context(bars, "SBIN.NS", indices).benchmark_move.iloc[3], .015)
        indices.iloc[4:] = 200
        self.assertAlmostEqual(attach_context(bars, "SBIN.NS", indices).benchmark_move.iloc[3], .015)
        indices.loc[dates[3], "^NSEI"] = float("nan")
        self.assertTrue(pd.isna(attach_context(bars, "SBIN.NS", indices).benchmark_move.iloc[3]))

    def test_optional_signals_keep_the_same_price_and_strong_cutoff(self):
        dates = pd.bdate_range("2024-01-01", periods=210)
        bars = pd.DataFrame(dict(Open=100., High=101., Low=90., Close=100., Volume=500), index=dates)
        bars.loc[dates[204], "Close"] = 91.5
        self.assertEqual(signal_threshold(bars.iloc[:205]), 1.25)
        bars["benchmark_move"] = 0.01
        sample, = walk_forward(bars, 1, as_of=dates[-1].date())
        self.assertAlmostEqual(sample["predicted"], 1.125)
        self.assertEqual((sample["signal"], sample["experimental"]), ("Hold", "Buy"))
        for value in (0.03, float("nan")):
            bars["benchmark_move"] = value
            quiet, = walk_forward(bars, 1, as_of=dates[-1].date())
            self.assertAlmostEqual(quiet["predicted"], sample["predicted"])
            self.assertEqual(quiet["experimental"], "Hold")
        bars["benchmark_move"] = 0
        bars.loc[dates[204], "Open"] = 90
        self.assertEqual(signal_threshold(bars.iloc[:205]), 1.25)

    def test_daily_origins_cover_the_same_period_without_crossing_cutoff(self):
        dates = pd.date_range("2024-01-01", periods=20)
        columns = {c: range(100, 120) for c in ["Open", "High", "Low", "Close", "Volume"]}
        history = pd.DataFrame(columns, index=dates)
        with patch("backtest.process_stock_data", return_value=(None, "Hold", 112, None)) as fit:
            samples = list(walk_forward(history, 2, daily=True, as_of=dates[17].date()))
        self.assertEqual([sample["origin"] for sample in samples], list(dates[7:13]))
        self.assertEqual([sample["end"] for sample in samples], list(dates[12:18]))
        self.assertEqual([call.args[0].index[-1] for call in fit.call_args_list], list(dates[7:13]))

    def test_swing_return_ignores_noise_and_depends_on_relative_move(self):
        for price, expected in [(101, 0), (90, 0.012), (110, -0.004)]:
            close = pd.Series([100.] * 210 + [price])
            self.assertAlmostEqual(swing_return(close), expected)
            self.assertAlmostEqual(swing_return(close * 100), expected)

    def test_swing_uses_no_future_bars_or_forest(self):
        bars = pd.DataFrame({"Close": [100.] * 204 + [90.]}, index=pd.bdate_range("2023-01-01", periods=205))
        self.assertEqual(predict_price(bars.iloc[:-1], model="swing"), (None, None))
        price, date = predict_price(bars, model="swing")
        self.assertAlmostEqual(price, 91.08)
        self.assertGreater(pd.Timestamp(date), bars.index[-1])

    def test_blend_limits_gap_reversals_sustained_moves_and_outliers(self):
        close = pd.Series([100.] * 204 + [88.])
        opening = pd.Series([100.] * 205)
        self.assertAlmostEqual(blended_return(close, opening), 0.02)
        self.assertAlmostEqual(blended_return(close * 50, opening * 50), 0.02)
        self.assertAlmostEqual(blended_return(close, close), 0.005)
        close.iloc[-11] = 110
        self.assertAlmostEqual(blended_return(close, opening), 0.005)
        close.iloc[-11] = 100
        for price, expected in [(100, 0), (115, -0.02), (10, 0.05), (200, -0.05)]:
            close.iloc[-1] = price
            self.assertAlmostEqual(blended_return(close, opening), expected)

    def test_blend_requires_sufficient_history_and_valid_open(self):
        bars = pd.DataFrame({"Close": 100.}, index=pd.bdate_range("2023-01-01", periods=205))
        self.assertEqual(predict_price(bars), (None, None))
        bars["Open"] = 100.
        self.assertEqual(predict_price(bars.iloc[:-1]), (None, None))
        self.assertEqual(predict_price(bars)[0], 100.)
        bars.loc[bars.index[-1], "Open"] = 0
        self.assertEqual(predict_price(bars), (None, None))

    def test_future_bars_cannot_change_the_blended_forecast(self):
        dates = pd.bdate_range("2024-01-01", periods=210)
        bars = pd.DataFrame(dict(Open=100., Close=100., High=101., Low=87., Volume=500), index=dates)
        bars.loc[dates[204], "Close"] = 88.
        first, = walk_forward(bars, 1, as_of=dates[-1].date())
        bars.loc[dates[205]:, ["Open", "Close", "High"]] = 140.
        second, = walk_forward(bars, 1, as_of=dates[-1].date())
        self.assertAlmostEqual(first["predicted"], 2.)
        self.assertEqual(first["predicted"], second["predicted"])
        self.assertNotEqual(first["actual"], second["actual"])

    def test_sample_symbols_exist_in_the_dashboard(self):
        names = main.active_stock_names()
        self.assertFalse(set(NSE_SAMPLE + NSE_HOLDOUT) - names.keys())
        self.assertEqual(len(set(NSE_HOLDOUT)), 66)
        self.assertTrue(set(NSE_HOLDOUT).isdisjoint(NSE_SAMPLE))
        self.assertEqual(model_for_symbol("RELIANCE.NS"), "blend")
        for symbol in ("BTC-USD", "GC=F"):
            self.assertEqual(model_for_symbol(symbol), "forest")
        self.assertFalse(any(symbol.endswith(".BO") for symbol in names))

    def test_calibration_uses_returns_and_is_scale_invariant(self):
        close = pd.Series([100.] * 10 + [102.])
        for prices in (close, close * 50):
            self.assertAlmostEqual(calibrated_return(prices, 0.04), 0.006)

    def test_cutoff_is_inclusive_and_excludes_later_prices(self):
        dates = pd.date_range("2024-01-01", periods=15)
        data = {k: range(100, 115) for k in ["Open", "High", "Low", "Close", "Volume"]}
        frame = pd.DataFrame(data, index=dates)
        with patch("backtest.process_stock_data", return_value=(None, "Hold", 105, None)) as fit:
            sample, = walk_forward(frame, 1, model="forest", as_of=dates[10].date())
        self.assertEqual(sample["end"], dates[10])
        self.assertEqual(fit.call_args.args[0].index[-1], dates[5])
        self.assertEqual(fit.call_args.kwargs["model"], "forest")

    def test_training_ends_before_each_evaluation_window(self):
        dates = pd.date_range("2024-01-01", periods=17)
        frame = pd.DataFrame({key: range(100, 117) for key in ["Open", "High", "Low", "Close", "Volume"]}, index=dates)
        with patch("backtest.process_stock_data", return_value=(None, "Buy", 120, None)) as fit:
            samples = list(walk_forward(frame, 2))
        self.assertEqual([call.args[0].index[-1] for call in fit.call_args_list], [dates[5], dates[10]])
        self.assertEqual([sample["end"] for sample in samples], [dates[10], dates[15]])
        self.assertAlmostEqual(samples[0]["actual"], (110 / 105 - 1) * 100)


class HostedAccessTests(unittest.TestCase):
    @patch("main.HOSTED", True)
    @patch("main.chart_requests", new_callable=main.ChartRequests)
    @patch("main.check_gemini_access", return_value="ok")
    def test_hosted_guard_runs_before_provider_and_parsing(self, provider, limits):
        client = TestClient(main.app)
        headers = {"X-Market-Request": "chart"}
        path = "/api/gemini/check"
        self.assertEqual(client.post(path).status_code, 403)
        self.assertEqual(client.post("/api/predict_from_image").status_code, 403)
        self.assertEqual(client.post(path, headers={**headers, "Sec-Fetch-Site": "cross-site"}).status_code, 403)
        provider.assert_not_called()
        self.assertEqual(client.post(path, headers=headers).json(), {"status": "ok"})
        self.assertEqual(limits.active, 0)
        limits.active = 2
        limited = client.post(path, headers=headers)
        self.assertEqual(limited.status_code, 429)
        self.assertEqual(limited.headers["Retry-After"], "60")
        provider.assert_called_once()

    def test_chart_throttle_expires_after_a_minute(self):
        requests = main.ChartRequests()
        with patch("main.monotonic", return_value=0):
            for _ in range(6):
                self.assertTrue(requests.acquire())
                requests.active -= 1
            self.assertFalse(requests.acquire())
        with patch("main.monotonic", return_value=60):
            self.assertTrue(requests.acquire())

    @patch("main.MAX_CHART_MB", 4)
    @patch("main.gemini_chart")
    def test_oversized_images_are_not_sent_to_google(self, provider):
        res = TestClient(main.app).post("/api/predict_from_image",
                                        headers={"X-Market-Request": "chart"},
                                        files={"file": ("big.png", b"x" * (4 * 1024 * 1024 + 1))})
        self.assertEqual(res.status_code, 413)
        provider.assert_not_called()


class ChartTests(unittest.IsolatedAsyncioTestCase):
    def test_real_chart_headers_identify_the_full_company(self):
        for label, ticker in [
            ("HDFC BANK LTD 1D NSE 02,014.60 H2,026.30", "HDFCBANK.NS"),
            ("HDFC Bank, 1D, NSE", "HDFCBANK.NS"),
            ("STATE BANK OF INDIA, 1D, NSE 0797.20 H802.70", "SBIN.NS"),
            ("Bank of India, 1D", "BANKINDIA.NS"),
            ("RELIANCE INDS, 1D, NSE", "RELIANCE.NS"),
        ]:
            self.assertEqual(main._extract_symbol_from_chart_text(label), ticker)
        self.assertIsNone(main._extract_symbol_from_chart_text("STATE BANK OF INDIA and BANK OF INDIA"))

    @patch("chart_analysis._access", None)
    @patch("chart_analysis.genai.Client")
    @patch("chart_analysis.configuration", return_value=("test", "test"))
    def test_singleton_gemini_response_is_not_discarded(self, config, client):
        models = client.return_value.__enter__.return_value.models
        result = dict(symbol="HDFCBANK", prediction="Long", entry_price=2023.6, exit_price=2055)
        for data in (result, [result], [], [result, result], None):
            models.generate_content.return_value.text = json.dumps(data)
            expected = (result, None) if data in (result, [result]) else (None, "unreadable")
            self.assertEqual(chart_analysis.gemini_chart(b"fixture", "image/jpeg"), expected)

    @patch("main.gemini_chart")
    @patch("main.read_chart")
    async def test_axis_mismatch_and_ambiguous_chart_are_rejected_before_upload(self, read, provider):
        for text in ("RELIANCE INDS, 1D, NSE H2487.70 L2462.00 C2479.35\n540.00\n534.60\n520.55\n502.80\n487.40",
                     "HDFC Bank and State Bank of India 1D NSE"):
            read.return_value = (text, "image/png")
            with self.assertRaises(HTTPException) as caught:
                await main.predict_from_image(UploadFile(file=io.BytesIO(b"fixture")))
            self.assertEqual(caught.exception.status_code, 422)
        provider.assert_not_called()

    @patch("main.get_stock_cache", new_callable=AsyncMock)
    @patch("main.asyncio.sleep", new_callable=AsyncMock)
    @patch("main.gemini_chart")
    @patch("main.read_chart", return_value=("Published on TradingView.com, Dec 13, 2023\nHDFC Bank 1D NSE", "image/png"))
    async def test_dated_chart_never_substitutes_market_price(self, read, provider, sleep, cache):
        result = dict(symbol="HDFC Bank, 1D, NSE", prediction="Long", entry_price=1336.55, exit_price=1380)
        provider.side_effect = [(None, "unavailable"), (result, None), (None, "unreadable")]
        response = await main.predict_from_image(UploadFile(file=io.BytesIO(b"fixture")))
        self.assertEqual((response.symbol, response.source, response.entry_price), ("HDFCBANK.NS", "vision", 1336.55))
        sleep.assert_awaited_once()
        with self.assertRaises(HTTPException) as caught:
            await main.predict_from_image(UploadFile(file=io.BytesIO(b"fixture")))
        self.assertEqual(caught.exception.status_code, 422)
        cache.assert_not_awaited()

    @patch("chart_analysis._access", None)
    @patch("chart_analysis.genai.Client")
    @patch("chart_analysis.configuration")
    async def test_access_check_does_not_upload_images_or_return_secrets(self, config, client):
        config.return_value = ("", "test")
        self.assertEqual(await main.check_chart_provider(), {"status": "not_configured"})
        client.assert_not_called()
        config.return_value = ("secret", "test")
        models = client.return_value.__enter__.return_value.models
        models.count_tokens.side_effect = [
            ClientError(403, {"error": {"message": "secret is not allowed"}}), None]
        self.assertEqual(await main.check_chart_provider(), {"status": "access_denied"})
        self.assertEqual(await main.check_chart_provider(), {"status": "ok"})
        models.count_tokens.assert_called_with(model="test", contents="test")
        models.generate_content.assert_not_called()

    @staticmethod
    def candles(rising, volume=False):
        image = Image.new("RGB", (300, 200), "white")
        draw = ImageDraw.Draw(image)
        for i in range(12):
            x, y = 10 + 22 * i, 145 - 10 * i if rising else 25 + 10 * i
            color = "#03a969" if rising else "#e23124"
            draw.rectangle((x, y, x + 9, 180 if volume else y + 9), fill=color)
        data = io.BytesIO()
        image.save(data, format="PNG")
        return data.getvalue()

    def test_local_match_requires_candles_and_sufficient_similar_history(self):
        up = chart_analysis.daily_candles(self.candles(True))
        down = chart_analysis.daily_candles(self.candles(False))
        self.assertIsNone(chart_analysis.daily_candles(self.candles(True, volume=True)))
        history = pd.DataFrame({"Close": range(100, 250)})
        self.assertIsNone(chart_analysis.match_pattern(down, history))
        self.assertIsNone(chart_analysis.match_pattern(up, history.iloc[:60]))
        self.assertEqual(chart_analysis.match_pattern(up, history)[0], "Long")
        self.assertEqual(chart_analysis.match_pattern(down, history.iloc[::-1])[0], "Short")

    @patch("chart_analysis._access", None)
    @patch("chart_analysis.genai.Client")
    @patch("chart_analysis.dotenv_values")
    @patch.dict("os.environ", {"GOOGLE_API_KEY": "", "GEMINI_API_KEY": ""})
    def test_blocked_key_never_sends_chart_and_rotation_recovers(self, config, client):
        models = client.return_value.__enter__.return_value.models
        models.count_tokens.side_effect = [ClientError(403, {"error": {"message":
            "Your API key was reported as leaked. Please use another API key."}}), None]
        config.return_value = {"GOOGLE_API_KEY": "blocked-test-value"}
        self.assertEqual(chart_analysis.check_gemini_access(), "blocked_key")
        for _ in range(2):
            self.assertEqual(chart_analysis.gemini_chart(b"test", "image/png"), (None, "blocked_key"))
        models.generate_content.assert_not_called()
        models.count_tokens.assert_called_once()
        config.return_value = {"GOOGLE_API_KEY": "replacement-test-value"}
        self.assertEqual(chart_analysis.check_gemini_access(), "ok")
        models.generate_content.return_value.text = '{"symbol":"INFY"}'
        self.assertEqual(chart_analysis.gemini_chart(b"test", "image/png"), ({"symbol": "INFY"}, None))
        models.generate_content.assert_called_once()
        self.assertEqual(models.count_tokens.call_count, 2)
        self.assertEqual(client.call_args.kwargs["api_key"], "replacement-test-value")

    @patch("main.read_chart", return_value=("RELIANCE.NS 120 daily", "image/png"))
    @patch("main.get_stock_cache", new_callable=AsyncMock)
    @patch("main.get_live_stock_detail_data", new_callable=AsyncMock)
    @patch("main.gemini_chart", return_value=(None, "blocked_key"))
    async def test_chart_pattern_changes_the_forecast_for_the_same_ticker(self, provider, history, cache, read):
        cache.return_value = [dict(symbol="RELIANCE.NS", prediction="Hold", price=120, predicted_price=121)]
        history.return_value = pd.DataFrame({"Close": range(100, 250)})
        up = await main.predict_from_image(UploadFile(file=io.BytesIO(self.candles(True))))
        down = await main.predict_from_image(UploadFile(file=io.BytesIO(self.candles(False))))
        self.assertEqual((up.source, up.prediction, up.gemini_status), ("pattern", "Long", "blocked_key"))
        self.assertEqual((down.source, down.prediction, down.exit_price), ("market", "Hold", 121))

    def test_missing_or_ambiguous_symbol_is_not_guessed(self):
        for text in ("RELIANCE.NS and INFY 100", "NOTRELIANCE 100", "ABC.BO 100"):
            self.assertIsNone(main._extract_symbol_from_chart_text(text))
        self.assertEqual(main._extract_symbol_from_chart_text("BTC/USD 100"), "BTC-USD")
        self.assertEqual(main._extract_symbol_from_chart_text("XAUUSD 100"), "GC=F")

    def test_blank_and_corrupt_images_are_rejected_before_analysis(self):
        blank = io.BytesIO()
        Image.new("RGB", (40, 40), "white").save(blank, "PNG")
        for data in (blank.getvalue(), b"invalid"):
            with self.assertRaises(HTTPException) as caught:
                main.read_chart(data)
            self.assertEqual(caught.exception.status_code, 422)

    @patch("main.get_stock_cache", new_callable=AsyncMock)
    async def test_lookup_requires_prices_and_a_cached_target(self, cache):
        cache.return_value = []
        for text, code in [("RELIANCE", 422), ("RELIANCE 1234", 503)]:
            with self.assertRaises(HTTPException) as caught:
                await main.local_image_forecast(text)
            self.assertEqual(caught.exception.status_code, code)

    @patch("main.read_chart", return_value=("RELIANCE.NS 120", "image/png"))
    @patch("main.get_stock_cache", new_callable=AsyncMock)
    @patch("main.gemini_chart")
    async def test_only_consistent_chart_responses_are_labeled_vision(self, provider, cache, read):
        cache.return_value = [dict(symbol="RELIANCE.NS", prediction="Hold", price=120, predicted_price=121)]
        valid = dict(symbol="RELIANCE", prediction="Long", entry_price=120, exit_price=130)
        for changes in ({}, {"symbol": "INFY"}, {"exit_price": 90}, {"entry_price": True}):
            provider.return_value = ({**valid, **changes}, None)
            result = await main.predict_from_image(UploadFile(file=io.BytesIO(b"fixture")))
            self.assertEqual(result.symbol, "RELIANCE.NS")
            self.assertEqual(result.source, "market" if changes else "vision")
            self.assertEqual(result.prediction, "Hold" if changes else "Long")
            self.assertEqual(result.exit_price, 121 if changes else 130)


if __name__ == "__main__":
    unittest.main()
