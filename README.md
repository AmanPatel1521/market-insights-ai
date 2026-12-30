# Market Insights AI

Market Insights AI is a web application that provides stock market analysis, predictions, and insights using technical indicators and artificial intelligence. It features a real-time dashboard, detailed stock analysis with interactive charts, and an innovative AI-powered feature to predict trades from stock chart images.

## Features

*   **Real-time Stock Dashboard**: View a list of stocks with their latest prices, daily changes, and AI-driven buy/sell/hold recommendations.
*   **Search and Filter**: Easily search for specific stocks or filter them by price range and prediction type.
*   **Detailed Stock View**: Dive deep into each stock with a detailed view that includes historical price data and an interactive chart.
*   **Interactive Financial Charts**: The dashboard and stock detail pages share candle, bar, area and line views, drawing tools, technical studies, zoom, fullscreen and PNG export. Drawings stay in this browser per symbol and interval. Forecasts and signal markers remain daily regardless of the chart interval.
*   **TradingView**: The official widget loads only when selected, using its own feed for crypto and spot gold. It uses BNB/USDT and XAUUSD, while the in-app quotes and forecasts use BNB/USD and gold futures (GC=F). NSE symbols open on TradingView because its embedded widget does not offer NSE data.
*   **AI Chart Prediction**: Upload an image of a stock chart and let the AI analyze it to suggest a trade, including entry and exit prices.
*   **Quote updates**: Yahoo quotes stream to the dashboard when available. Forecasts refresh every five minutes.

## Technology Stack

### Backend

*   **Framework**: FastAPI
*   **Data Source**: Yahoo Finance (`yfinance`), NSE daily equity archive for missing closing prices.
*   **Data Analysis**: pandas, NumPy, scikit-learn, ta
*   **AI/ML**: Google Gemini for image-based predictions, a statistical return model for NSE stocks, and RandomForestRegressor for crypto and gold.
*   **Database/Cache**: Redis for caching stock data.
*   **WebSockets**: For real-time communication with the frontend.
*   **Other**: Gunicorn, Uvicorn, python-multipart, Pillow, thefuzz

### Frontend

*   **Framework**: Next.js (with App Router)
*   **Language**: TypeScript
*   **UI Library**: Material-UI (MUI)
*   **Charting**: `klinecharts` and the [TradingView Advanced Chart widget](https://www.tradingview.com/widget-docs/widgets/charts/advanced-chart/)
*   **Styling**: Tailwind CSS
*   **Linting/Formatting**: ESLint

## Getting Started

### Prerequisites

*   Python 3.10+
*   Node.js 18.17+
*   Redis (optional for local use)
*   Optional: Google API key for Gemini analysis. Local ticker recognition uses Tesseract or macOS with Swift and Vision.

### Backend Setup

1.  **Clone the repository:**
    ```bash
    git clone https://github.com/your-username/market-insights-ai.git
    cd market-insights-ai/backend
    ```

2.  **Create a virtual environment and install dependencies:**
    ```bash
    python -m venv venv
    source venv/bin/activate  # On Windows, use `venv\Scripts\activate`
    pip install -r requirements.txt
    ```

3.  **Set up environment variables:**
    In `backend/.env`, set only the services you use. Omit the Google key for local image processing and omit Redis for in-memory caching.
    ```
    GOOGLE_API_KEY="your_google_api_key"
    REDIS_URL="redis://localhost:6379"
    ```

4.  **Run the backend server:**
    ```bash
    uvicorn main:app --reload
    ```
    The backend will be running at `http://127.0.0.1:8000`.

### Frontend Setup

1.  **Navigate to the frontend directory:**
    ```bash
    cd ../frontend
    ```

2.  **Install dependencies:**
    ```bash
    npm install
    ```

3.  **Set up environment variables:**
    Create a `.env.local` file in the `frontend` directory and add the backend API URL:
    ```
    NEXT_PUBLIC_API_URL="http://127.0.0.1:8000"
    ```

4.  **Run the frontend development server:**
    ```bash
    npm run dev
    ```
    The application will be available at `http://localhost:3000`.

## Vercel deployment

Deploy **from the repository root**, not from `frontend/`. [Vercel Services](https://vercel.com/docs/services)
builds Next.js and the FastAPI container together. Routes under `/api/`, `/ws/` and
`/health` go to the backend. Stock pages use the internal `BACKEND_URL` binding.
Leave both `NEXT_PUBLIC_API_URL` and `BACKEND_URL` unset in project settings.

1. Run `npx vercel@latest login`. On a new computer, run `npx vercel@latest link` and select the existing project.
2. Run `npx vercel@latest deploy --dry --json` and verify that no local env files appear in `files`.
3. Run `npx vercel@latest deploy --environment preview` to test changes, then
   `npx vercel@latest deploy --prod` to publish. A new project's first deployment is production.
4. Check `/health`, then open `/dashboard` and wait for the first market batch.
   Test a stock link, chart upload and live quote updates.

**Access:** In Vercel, keep [Vercel Authentication](https://vercel.com/docs/deployment-protection/methods-to-protect-deployments/vercel-authentication)
set to **All Deployments**, including production. This is a project setting, not part
of the source files. On a new project enable it before deploying. Verify signed-out
access to the dashboard, API and WebSocket is denied. Never expose the container
directly: it relies on Vercel for authentication. Revoke unused sharing links and
automation secrets. Only invite people who should be able to spend API quota.

The hosted app limits images to 4 MB. Chart POSTs require the same-origin UI's
`X-Market-Request: chart` header. Each instance accepts at most two concurrent
requests and six per minute across uploads and key checks. This is a burst limit,
not a billing cap or a substitute for authentication.

**Gemini:** For free-tier use, verify the key belongs to a project with no billing
account in [AI Studio](https://aistudio.google.com/billing). Do not enable billing.
Store only `GOOGLE_API_KEY` as a Vercel Production Secret, never a `NEXT_PUBLIC_`
variable. Redeploy, then test an upload and verify the source is `vision`. Google
may use free-tier inputs to improve its products. Only upload non-sensitive charts.
Remove the secret and redeploy before linking a billing account. With no key, the
container can still use Tesseract and market data. A token check does not verify billing.

The five-minute scheduler runs **while a backend instance is active**. Containers can
scale to zero. On a cold start, data loads in batches; an optional hosted `REDIS_URL`
can share snapshots across instances. Use a dedicated Redis database per environment.
WebSockets reconnect automatically after a disconnect. An always-on background refresh
would require a separate worker.

## API Endpoints

The backend provides the following main API endpoints:

*   `GET /api/top-stocks`: Get a list of top stocks, with optional price filtering.
*   `GET /api/search-stocks`: Search for stocks by name or symbol.
*   `GET /api/stock/{symbol}`: Get detailed information for a specific stock, including historical data.
*   `GET /api/chart/{symbol}?interval=5m`: Up to 2,000 OHLCV candles with indicator values. Intervals: `1m`, `5m`, `15m`, `30m`, `1h`, `1d`, `1wk`, `1mo`. Intraday timestamps include the provider's UTC offset; the app displays IST. Daily and longer intervals use session dates.
*   `POST /api/predict_from_image`: Upload a stock chart image for AI-based prediction.
*   `POST /api/gemini/check`: Check the configured key using a text-only token-count request. Returns a status, never a key or a raw provider response.
*   `WS /ws/stock-updates`: A snapshot on connection and after each model refresh, plus complete rows for changed symbols batched every half second. Merge rows by symbol.

## Local operation

With dependencies installed, run `bash start.sh` from the repository root and open [the dashboard](http://127.0.0.1:3000/dashboard). Both services listen on the loopback interface. Yahoo Finance and news downloads require internet access.

The connection badge refers to the local WebSocket. The selected symbol shows either a Yahoo quote timestamp in IST or a daily snapshot date. Yahoo coverage varies and quotes can be delayed. The gold instrument displayed as XAUUSD uses Yahoo gold futures (`GC=F`). News results are cached for 15 minutes.

On a cold start the dashboard fills in batches. Scheduled refreshes keep existing rows visible until the new data is ready. Run `python3 -B -m unittest discover -s backend` for offline checks.

## Reproduce the backtest

### Experimental NSE signals

Dashboard Settings has an opt-in switch for experimental NSE signals. Standard calls and all price targets stay unchanged. An extra Buy or Sell requires the existing technical check, agreement between three-session momentum and the sum of five intraday returns, and an absolute three-session benchmark move no greater than 2%. The benchmark averages Nifty 50 and an industry proxy, using Nifty alone where necessary. The cutoff is one third of 50-session daily volatility, bounded between 1% and 1.25%. Missing market data keeps the standard cutoff. Extra calls cannot become Strong calls. Opposing news or a narrowing live target can suppress them.

Compare the two modes on the same five-session windows. The second command uses 83 additional NSE symbols outside the dashboard library. Repeat with `--as-of 2024-12-17` for the earlier window. Add `--daily` for an overlapping start-date sensitivity check.

```bash
python3 -B backend/backtest.py --dashboard --experimental --periods 94 --as-of 2026-12-17
python3 -B backend/backtest.py --experimental --periods 94 --as-of 2026-12-17 \
  ABCAPITAL.NS ABFRL.NS AIAENG.NS ALKYLAMINE.NS ANGELONE.NS ANURAS.NS ASTRAL.NS \
  ATUL.NS AVANTIFEED.NS BATAINDIA.NS BBTC.NS BDL.NS BSE.NS CDSL.NS \
  CESC.NS CGPOWER.NS CHAMBLFERT.NS COROMANDEL.NS CROMPTON.NS CUB.NS DEEPAKFERT.NS \
  DELTACORP.NS ESCORTS.NS FEDERALBNK.NS FINCABLES.NS FLUOROCHEM.NS FSL.NS GESHIP.NS \
  GODREJPROP.NS HDFCAMC.NS HDFCLIFE.NS HINDZINC.NS ICICIGI.NS IEX.NS IIFL.NS \
  INDHOTEL.NS INDUSTOWER.NS INOXWIND.NS JINDALSAW.NS JSWENERGY.NS KAJARIACER.NS KALYANKJIL.NS \
  KEC.NS KFINTECH.NS LICHSGFIN.NS LT.NS MCX.NS MFSL.NS MOTILALOFS.NS \
  NAVINFLUOR.NS NETWORK18.NS OBEROIRLTY.NS OFSS.NS OIL.NS PFC.NS PHOENIXLTD.NS \
  POLYMED.NS PRESTIGE.NS PVRINOX.NS RAMCOIND.NS RECLTD.NS REDINGTON.NS ROUTE.NS \
  SAIL.NS SBICARD.NS SBILIFE.NS SCHAEFFLER.NS SIEMENS.NS SKFINDIA.NS SOLARINDS.NS \
  STAR.NS SUMICHEM.NS SUPREMEIND.NS TATACONSUM.NS TATAPOWER.NS TEAMLEASE.NS TIINDIA.NS \
  TORNTPHARM.NS TORNTPOWER.NS VGUARD.NS WHIRLPOOL.NS ZEEL.NS ZENSARTECH.NS
```

| Sample | Forecasts | Standard direction hits on calls | With extras | Targets met at fifth close, standard to expanded |
| --- | ---: | ---: | ---: | ---: |
| 190 tracked, 2023-24 | 17,853 | 73/123 | 110/172 | 57 to 83 |
| 190 tracked, 2025-26 | 17,860 | 52/102 | 68/123 | 47 to 61 |
| 83 additional, 2023-24 | 7,763 | 42/74 | 52/95 | 27 to 36 |
| 83 additional, 2025-26 | 7,802 | 25/53 | 30/67 | 19 to 23 |

On tracked stocks in 2025-26 the expanded mode scored 44/87 Buy and 24/36 Sell directions, versus 31/69 and 21/33. Across **all** 17,860 targets the result was unchanged: 9,090 correct directions and 3.230 percentage points of mean absolute return error. The apparent gain in signal precision did not generalize: the additional stocks did worse, and on overlapping daily starts the tracked sample scored 396/664 versus 311/520. This is why the option defaults off. The underlying stocks share market conditions, some were used during development, and these figures exclude news, live quotes, costs and image analyses.

### Historical model comparisons

Run from the repository root with internet access. Compare the current blend against the previous swing model on the same daily bars:

```bash
python3 -B backend/backtest.py --holdout --periods 94 --swing --as-of 2026-12-17
python3 -B backend/backtest.py --nse --periods 12 --swing --as-of 2026-12-17
```

The first run uses 66 NSE symbols reserved before selecting the final formula. The other 124 stocks were used for development, including 50 used to reject an earlier candidate. The dates overlap development, so this tests new symbols, not a new market period. Each forecast uses up to two trailing years through the forecast date and is scored five valid bars later. The default steps do not overlap within a symbol. The cutoff includes the specified day; omitting it drops the latest bar in case it is incomplete.

| 66 stocks, grouped by target year | Correct direction, swing to blend | Mean absolute return error (percentage points), swing to blend | No-change error | Buy/Sell hits, swing to blend |
| --- | --- | --- | --- | --- |
| 2025 | 1577/3036 to 1541/3036 | 3.162 to 3.164 | 3.164 | 65/119 to 8/15 |
| 2026 | 1578/3168 to 1658/3168 | 3.435 to 3.402 | 3.407 | 64/118 to 14/23 |
| Jan 21, 2025 to Dec 17, 2026 | 3155/6204 to 3199/6204 | 3.302 to 3.286 | 3.288 | 129/237 to 22/38 |

Direction includes Hold targets. Always predicting a rise scored 3032/6204. The blend produced 6166 Holds, 13/24 correct Buy calls and 9/14 correct Sell calls, including strong signals. Only 0.61% of forecasts were actionable, down from 3.82%. This small sample cannot establish reliable trading performance. Error improved for 42 of 66 stocks, but 2025 was worse overall. Both the direction and error differences are small relative to variation across weeks.

With `--daily`, the same 66 stocks yielded 15743/30756 to 15887/30756 correct directions and 3.332 to 3.320 points of error (unchanged: 3.324). Adjacent targets overlap; do not add these observations to the main comparison. On the shorter 18-stock check (second command), direction went from 95/216 to 104/216, error from 3.253 to 3.187 (unchanged: 3.175), and the blend made no Buy/Sell calls.

These are historical price and technical-signal checks, not simulations of net returns. They use today's symbol list and exclude live ticks, trading costs, historical news, image analysis and Gemini. The data provider can revise historical bars. The live fallback for an incomplete latest close is never applied retroactively in the backtest.

### Earlier samples

The commands below rerun the earlier samples against the calibrated forest using today's default model. The archived tables below record the older calibrated forest versus swing comparison, not today's blend.

```bash
python3 -B backend/backtest.py --periods 48 --previous --as-of 2025-12-31 \
  ATGL.NS BALKRISIND.NS BEL.NS BERGEPAINT.NS BIOCON.NS CHOLAFIN.NS \
  CONCOR.NS CUMMINSIND.NS DRREDDY.NS GILLETTE.NS GRASIM.NS HAVELLS.NS \
  HERITGFOOD.NS IDBI.NS IDEA.NS IGL.NS INDIANB.NS IRB.NS \
  IRCTC.NS JPPOWER.NS LTF.NS LTTS.NS MANAPPURAM.NS MAXHEALTH.NS \
  NH.NS PGHL.NS PIIND.NS PNB.NS SHAKTIPUMP.NS TATACHEM.NS \
  VBL.NS YESBANK.NS
python3 -B backend/backtest.py --periods 24 --previous --as-of 2026-12-15 \
  RELIANCE.NS HDFCBANK.NS INFY.NS TCS.NS ITC.NS SBIN.NS \
  AXISBANK.NS BHARTIARTL.NS HINDUNILVR.NS TATASTEEL.NS MARUTI.NS HCLTECH.NS \
  SUNPHARMA.NS ONGC.NS NTPC.NS BAJFINANCE.NS WIPRO.NS ICICIBANK.NS \
  ALKEM.NS AMBER.NS AMBUJACEM.NS BANDHANBNK.NS BANKBARODA.NS BEML.NS \
  BHARATFORG.NS CANBK.NS DEEPAKNTR.NS EICHERMOT.NS ENDURANCE.NS EXIDEIND.NS \
  GAIL.NS GODREJCP.NS HEROMOTOCO.NS MGL.NS MMTC.NS POLYCAB.NS \
  RITES.NS SHRIRAMFIN.NS SUZLON.NS UNIONBANK.NS WELCORP.NS ZYDUSLIFE.NS
```

Without a symbol list, the default includes six NSE stocks, BTC and gold futures. Use `--nse` for the original 18 NSE stocks, `--previous` to compare against the calibrated forest or `--compare` for the original, uncalibrated forest.

Mean absolute return errors (MAE) are in percentage points. Direction counts include Hold targets; signal hits exclude Holds. The earlier 42-stock figures here are calculated from all 1,008 observations, not rounded subgroup averages.

| Sample | Direction, calibrated to swing | MAE, calibrated to swing | Unchanged MAE | Signal hits, calibrated to swing |
| --- | --- | --- | --- | --- |
| 32 NSE stocks, Jan 13 to Dec 31, 2025 | 822/1536 to 846/1536 | 3.31 to 3.27 | 3.30 | 77/115 to 36/50 |
| 42 NSE stocks, Jun 22 to Dec 15, 2026 | 518/1008 to 519/1008 | 3.20 to 3.14 | 3.16 | 31/53 to 16/21 |

The error improvements over an unchanged price are small. Most estimates result in Hold. Of 71 actionable signals, 68 were buys and only 3 were sells. Historical instruments share market conditions, and the sample uses currently tracked symbols. These results do not establish profitability or reliable sell-side accuracy. They exclude live ticks, trading costs, historical news (not archived), image analysis and Gemini. The data provider can revise historical bars.

### Recent-window check

Run `python3 -B backend/backtest.py --nse --periods 12 --previous --as-of 2026-12-17` for the September 18 to December 17, 2026 window. Append `--daily` to evaluate all 56 possible starts per stock in the same span. Daily targets overlap and must not be counted as independent observations or added to the non-overlapping totals.

| 18 NSE stocks | Direction, calibrated to swing | MAE, calibrated to swing | Unchanged MAE | Signal hits, calibrated to swing |
| --- | --- | --- | --- | --- |
| Five-session steps | 109/216 to 95/216 | 3.17 to 3.25 | 3.17 | 5/7 to 1/2 |
| Daily steps | 502/1008 to 462/1008 | 3.20 to 3.21 | 3.16 | 29/47 to 7/11 |

Both checks showed weaker directional accuracy and higher error for swing in this window. The period overlaps the earlier 42-stock comparison. It is a sensitivity check, not a new independent test.

## Prediction Logic

**NSE targets.** Start with 10% of each of two median five-session returns: the trailing two years and the last 200 observations. Average the three-session return with the sum of five open-to-close returns. Allow a 25% reversal of the portion beyond a 4% drop or 7% rise. Reduce this adjustment by three quarters if the preceding seven sessions already moved over 4% in that direction. Cap the five-session return estimate at +/-5%. These are empirical settings, not known future moves.

**Market data.** If the latest NSE bar has open, high, low and volume but lacks a close, look up the same date and EQ symbol in the NSE daily archive. Use the exchange close only if it falls within the bar's price range to the nearest paisa. Otherwise use the last complete bar. This applies to dashboard forecasts and detail charts.

**Signals.** Crypto and gold retain the original forest. Technical indicators and headlines from Mint, Economic Times and Business Standard inform signal labels. Buy/Sell requires at least 1.25% target distance and Strong requires at least 3%. Live ticks can reduce a label as the target approaches but cannot promote or reverse the model signal. Forecasts refresh every five minutes.

**Chart uploads.** Use a PNG, JPEG or WebP up to 10 MB and 20 megapixels. The dashboard requires Analyze Chart; the standalone prediction page submits on selection, drop or paste. There are three distinct sources:

- Gemini chart analysis: with a valid Google key, submitted charts are sent to Gemini. A key check uses a text-only request before sending the first chart. The app checks the returned ticker, direction and prices for consistency. The chart close is the rightmost visible price, not today's quote. Recognized dated TradingView exports do not fall back to a current quote if Gemini fails. A successful read does not verify the forecast, and repeating a request can change its result.
- Local candle pattern estimate: when Gemini is unavailable and OCR identifies a single ticker and a daily label, the app looks for 12 evenly spaced, separated red/green candle bodies. It compares their relative closing heights with that instrument's history. At least six matching windows (correlation at least 0.75) are required. The median subsequent five-session return is applied to today's market price, not a historical screenshot price. This is experimental and can misread overlays or multi-panel charts.
- Ticker match: if the pattern is not readable or lacks matches, the app shows the dashboard forecast for the detected symbol. This is not an analysis of the chart's shape.

**Gemini configuration.** Set `GOOGLE_API_KEY` in the ignored `backend/.env` (see `backend/.env.example`). An exported environment key takes precedence. A key reported as leaked must be revoked and replaced in [Google AI Studio](https://aistudio.google.com/apikey); changing the model cannot restore it. The file is reread on each submission. In Dashboard > Settings, use **Check Gemini access** after replacement. A successful text check does not verify image analysis; confirm the result says **Gemini chart analysis** on a non-sensitive test chart. Leave both `GOOGLE_API_KEY` and `GEMINI_API_KEY` unset for local image processing. The optional `GEMINI_MODEL` defaults to `gemini-3.5-flash-lite`.

## Disclaimer

This application is for informational and educational purposes only. The stock predictions and any other information provided should not be considered financial advice. Always do your own research and consult with a qualified financial advisor before making any investment decisions.
