from datetime import UTC, datetime
from math import isfinite

import yfinance as yf

INDICES = {"NIFTY50": "^NSEI", "SENSEX": "^BSESN", "BANKNIFTY": "^NSEBANK"}

PERIODS = {"5d", "1mo", "3mo", "6mo", "1y", "2y", "5y"}

INTERVALS = {"1d", "1wk", "1mo"}


def normalize_symbol(symbol: str) -> str:

    symbol = symbol.strip().upper()

    if not symbol or len(symbol) > 40:
        raise ValueError("Enter a valid symbol.")

    if symbol in INDICES:
        return INDICES[symbol]

    if symbol.startswith("^") or symbol.endswith((".NS", ".BO")):
        return symbol

    if "." in symbol:
        raise ValueError("Use an Indian NSE or BSE ticker.")

    return symbol + ".NS"


def number(value):

    try:
        value = float(value)

        return value if isfinite(value) else None

    except (TypeError, ValueError):
        return None


def fetched_at():
    return datetime.now(UTC).isoformat()


def fetch_history(
    symbol: str, period: str = "3mo", interval: str = "1d", limit: int = 100
) -> dict:

    if period not in PERIODS or interval not in INTERVALS:
        raise ValueError("Unsupported period or interval.")

    if not 1 <= limit <= 250:
        raise ValueError("Limit must be between 1 and 250.")

    ticker = normalize_symbol(symbol)

    history = yf.Ticker(ticker).history(
        period=period, interval=interval, auto_adjust=False
    )

    if history.empty or "Close" not in history:
        raise ValueError(f"No price data available for {ticker}.")

    history = history.dropna(subset=["Close"]).sort_index()

    if history.empty:
        raise ValueError(f"No price data available for {ticker}.")

    bars = []

    for date, row in history.tail(limit).iterrows():
        bars.append(
            {
                "date": str(date.date()),
                "open": number(row.get("Open")),
                "high": number(row.get("High")),
                "low": number(row.get("Low")),
                "close": number(row.get("Close")),
                "adjusted_close": number(row.get("Adj Close")),
                "volume": number(row.get("Volume")),
            }
        )

    return {
        "symbol": ticker,
        "source": "Yahoo Finance",
        "fetched_at": fetched_at(),
        "price_basis": ("Historical bars; latest bar may be delayed or incomplete"),
        "period": period,
        "interval": interval,
        "available_rows": len(history),
        "returned_rows": len(bars),
        "bars": bars,
    }


def fetch_fundamentals(symbol: str) -> dict:

    ticker = normalize_symbol(symbol)

    info = yf.Ticker(ticker).get_info()

    if not info:
        raise ValueError(f"No fundamentals available for {ticker}.")

    fields = {
        "market_cap": "marketCap",
        "trailing_pe": "trailingPE",
        "forward_pe": "forwardPE",
        "price_to_book": "priceToBook",
        "trailing_eps": "trailingEps",
        "roe_ratio": "returnOnEquity",
        "profit_margin_ratio": "profitMargins",
        "revenue_growth_ratio": "revenueGrowth",
        "total_revenue": "totalRevenue",
        "total_debt": "totalDebt",
        "free_cash_flow": "freeCashflow",
        "debt_to_equity_reported": "debtToEquity",
    }

    return {
        "symbol": ticker,
        "name": info.get("longName") or info.get("shortName"),
        "sector": info.get("sector"),
        "industry": info.get("industry"),
        "quote_currency": info.get("currency"),
        "financial_currency": info.get("financialCurrency"),
        "source": "Yahoo Finance",
        "fetched_at": fetched_at(),
        "metrics": {key: number(info.get(field)) for key, field in fields.items()},
    }


def fetch_financial_statement(
    symbol: str, statement: str = "income", frequency: str = "yearly", periods: int = 4
) -> dict:

    if frequency not in {"yearly", "quarterly"}:
        raise ValueError("Frequency must be yearly or quarterly.")

    if not 1 <= periods <= 8:
        raise ValueError("Periods must be between 1 and 8.")

    ticker = normalize_symbol(symbol)

    stock = yf.Ticker(ticker)

    methods = {
        "income": stock.get_income_stmt,
        "balance": stock.get_balance_sheet,
        "cashflow": stock.get_cash_flow,
    }

    if statement not in methods:
        raise ValueError("Statement must be income, balance or cashflow.")

    data = methods[statement](freq=frequency)

    if data.empty:
        raise ValueError(f"No {statement} statement available for {ticker}.")

    data = data.sort_index(axis=1, ascending=False).iloc[:, :periods]

    records = []

    for date, column in data.items():
        records.append(
            {
                "period_end": str(date.date()),
                "metrics": {str(key): number(value) for key, value in column.items()},
            }
        )

    return {
        "symbol": ticker,
        "statement": statement,
        "frequency": frequency,
        "source": "Yahoo Finance",
        "fetched_at": fetched_at(),
        "financial_currency": stock.get_info().get("financialCurrency"),
        "periods": records,
    }


def compare_fundamentals(symbols: list[str]) -> dict:

    if not 2 <= len(symbols) <= 5:
        raise ValueError("Compare between 2 and 5 stocks.")

    companies = []

    for symbol in symbols:
        try:
            companies.append(fetch_fundamentals(symbol))

        except Exception:
            companies.append({"symbol": symbol, "error": "Fundamentals unavailable."})

    return {
        "companies": companies,
        "comparison_basis": (
            "Provider-reported fundamentals; periods, "
            "currencies and accounting may differ."
        ),
    }


def fetch_indices() -> dict:

    indices = []

    for name, ticker in INDICES.items():
        try:
            bars = fetch_history(ticker, "5d", "1d", 2)["bars"]

            latest = bars[-1]

            previous = bars[-2] if len(bars) >= 2 else None

            close = latest["close"]
            old = previous["close"] if previous else None

            change = close - old if close is not None and old is not None else None

            indices.append(
                {
                    "name": name,
                    "symbol": ticker,
                    "value": close,
                    "date": latest["date"],
                    "previous_date": (previous["date"] if previous else None),
                    "change_points": (round(change, 2) if change is not None else None),
                    "change_pct": (
                        round(change / old * 100, 2)
                        if change is not None and old
                        else None
                    ),
                }
            )

        except Exception:
            indices.append(
                {"name": name, "symbol": ticker, "error": "Index data unavailable."}
            )

    return {
        "source": "Yahoo Finance",
        "price_basis": ("Latest available daily bar, not guaranteed live"),
        "indices": indices,
    }
