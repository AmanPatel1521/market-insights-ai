# Market Insights AI

Market Insights AI is a web application that provides stock market analysis, predictions, and insights using technical indicators and artificial intelligence. It features a real-time dashboard, detailed stock analysis with interactive charts, and an innovative AI-powered feature to predict trades from stock chart images.

## Features

*   **Real-time Stock Dashboard**: View a list of stocks with their latest prices, daily changes, and AI-driven buy/sell/hold recommendations.
*   **Search and Filter**: Easily search for specific stocks or filter them by price range and prediction type.
*   **Detailed Stock View**: Dive deep into each stock with a detailed view that includes historical price data and an interactive chart.
*   **Interactive Financial Charts**: Visualize stock performance with candlestick charts and toggle various technical indicators like RSI, MACD, SMA, EMA, Bollinger Bands, and more.
*   **AI Chart Prediction**: Upload an image of a stock chart and let the AI analyze it to suggest a trade, including entry and exit prices.
*   **Real-time Updates**: Stock prices and predictions are updated in real-time using WebSockets.

## Technology Stack

### Backend

*   **Framework**: FastAPI
*   **Data Source**: Yahoo Finance (`yfinance`)
*   **Data Analysis**: pandas, NumPy, scikit-learn, ta
*   **AI/ML**: Google Gemini for image-based predictions, RandomForestRegressor for price prediction.
*   **Database/Cache**: Redis for caching stock data.
*   **WebSockets**: For real-time communication with the frontend.
*   **Other**: Gunicorn, Uvicorn, python-multipart, Pillow, thefuzz

### Frontend

*   **Framework**: Next.js (with App Router)
*   **Language**: TypeScript
*   **UI Library**: Material-UI (MUI)
*   **Charting**: `lightweight-charts`
*   **Styling**: Tailwind CSS
*   **Linting/Formatting**: ESLint

## Getting Started

### Prerequisites

*   Python 3.9+
*   Node.js 18.17+
*   Redis
*   Google API Key (for the image prediction feature)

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
    Create a `.env` file in the `backend` directory and add your Google API key:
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

## API Endpoints

The backend provides the following main API endpoints:

*   `GET /api/top-stocks`: Get a list of top stocks, with optional price filtering.
*   `GET /api/search-stocks`: Search for stocks by name or symbol.
*   `GET /api/stock/{symbol}`: Get detailed information for a specific stock, including historical data.
*   `POST /api/predict_from_image`: Upload a stock chart image for AI-based prediction.
*   `WS /ws/stock-updates`: WebSocket endpoint for real-time stock data updates.

## Prediction Logic

Market Insights AI uses two main methods for prediction:

1.  **Technical Indicator-Based Prediction**: For the main dashboard, the backend calculates a score based on a variety of technical indicators (RSI, MACD, SMA, etc.). This score is then used to generate a "Strong Buy", "Buy", "Hold", "Sell", or "Strong Sell" recommendation. A `RandomForestRegressor` model is also used to predict the next business day's price.

2.  **Image-Based Prediction**: This feature uses the Google Gemini Vision model. When a user uploads a stock chart image, the model analyzes the patterns in the chart to identify the stock symbol and suggest a trade (Long or Short) with potential entry and exit prices.

## Disclaimer

This application is for informational and educational purposes only. The stock predictions and any other information provided should not be considered financial advice. Always do your own research and consult with a qualified financial advisor before making any investment decisions.
