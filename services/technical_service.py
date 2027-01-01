from math import isfinite, sqrt

import pandas as pd


def rounded(value):

    if value is None or not isfinite(float(value)):
        return None

    return round(float(value), 4)


def valid_prices(series):

    return all(isfinite(float(x)) and x > 0 for x in series)


def relationship(a, b):

    if a is None or b is None or not isfinite(float(a)) or not isfinite(float(b)):
        return None

    if a > b:
        return "above"

    if a < b:
        return "below"

    return "equal"


def calculate_rsi(prices, period=14):

    if len(prices) <= period:
        return None

    changes = prices.diff().dropna()

    gains = changes.clip(lower=0)

    losses = -changes.clip(upper=0)

    avg_gain = gains.iloc[:period].mean()
    avg_loss = losses.iloc[:period].mean()

    for gain, loss in zip(gains.iloc[period:], losses.iloc[period:]):
        avg_gain = (avg_gain * (period - 1) + gain) / period

        avg_loss = (avg_loss * (period - 1) + loss) / period

    if avg_loss == 0:
        return 50.0 if avg_gain == 0 else 100.0

    rs = avg_gain / avg_loss

    return 100 - (100 / (1 + rs))


def calculate_indicators(bars: list) -> dict:

    if not bars:
        raise ValueError("No historical prices available.")

    df = pd.DataFrame(bars)

    df = df.sort_values("date").drop_duplicates("date", keep="last")

    raw = pd.to_numeric(df["close"], errors="coerce")

    if not valid_prices(raw):
        raise ValueError("Historical data contains invalid closing prices.")

    prices = raw
    basis = "Close"

    if "adjusted_close" in df:
        adjusted = pd.to_numeric(df["adjusted_close"], errors="coerce")

        if valid_prices(adjusted):
            prices = adjusted
            basis = "Adj Close"

    # Simple moving averages

    sma20 = prices.rolling(20).mean().iloc[-1]
    sma50 = prices.rolling(50).mean().iloc[-1]
    sma200 = prices.rolling(200).mean().iloc[-1]

    # Exponential moving averages

    ema12 = prices.ewm(span=12, adjust=False, min_periods=12).mean()

    ema26 = prices.ewm(span=26, adjust=False, min_periods=26).mean()

    # MACD

    macd = ema12 - ema26

    signal = macd.ewm(span=9, adjust=False, min_periods=9).mean()

    histogram = macd - signal

    # Bollinger Bands

    std20 = prices.rolling(20).std(ddof=0).iloc[-1]

    # Historical volatility

    daily_returns = prices.pct_change(fill_method=None)

    volatility = daily_returns.rolling(20).std().iloc[-1] * sqrt(252) * 100

    # Recent price performance

    latest = prices.iloc[-1]

    return_20 = (latest / prices.iloc[-21] - 1) * 100 if len(prices) > 20 else None

    return {
        "price_date": str(df["date"].iloc[-1]),
        "price_basis": basis,
        "observations": len(prices),
        "latest_close": rounded(raw.iloc[-1]),
        "analysis_price": rounded(latest),
        "moving_averages": {
            "sma_20": rounded(sma20),
            "sma_50": rounded(sma50),
            "sma_200": rounded(sma200),
            "ema_12": rounded(ema12.iloc[-1]),
            "ema_26": rounded(ema26.iloc[-1]),
        },
        "rsi_14": rounded(calculate_rsi(prices)),
        "macd": {
            "line": rounded(macd.iloc[-1]),
            "signal": rounded(signal.iloc[-1]),
            "histogram": rounded(histogram.iloc[-1]),
        },
        "bollinger_bands": {
            "upper": rounded(sma20 + 2 * std20),
            "middle": rounded(sma20),
            "lower": rounded(sma20 - 2 * std20),
        },
        "annualized_volatility_20d_pct": rounded(volatility),
        "trend": {
            "price_vs_sma_50": relationship(latest, sma50),
            "sma_50_vs_sma_200": relationship(sma50, sma200),
            "return_20d_pct": rounded(return_20),
        },
    }


def fetch_technical_indicators(symbol: str) -> dict:

    from services.market_service import fetch_history

    history = fetch_history(symbol=symbol, period="2y", interval="1d", limit=250)

    indicators = calculate_indicators(history["bars"])

    return {
        "symbol": history["symbol"],
        "source": history["source"],
        "fetched_at": history["fetched_at"],
        "data_note": history["price_basis"],
        **indicators,
    }
