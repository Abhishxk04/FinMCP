from datetime import UTC, date, datetime
from numbers import Real

import pandas as pd
import yfinance as yf

from services.market_service import fetched_at, normalize_symbol, number


def metadata(symbol: str) -> dict:

    return {"symbol": symbol, "source": "Yahoo Finance", "fetched_at": fetched_at()}


def clean_json(value):

    if isinstance(value, dict):
        return {str(k): clean_json(v) for k, v in value.items()}

    if isinstance(value, (list, tuple)):
        return [clean_json(v) for v in value]

    if pd.isna(value):
        return None

    if isinstance(value, (datetime, date)):
        return value.isoformat()

    if isinstance(value, (str, bool)):
        return value

    if isinstance(value, Real):
        return number(value)

    return str(value)


def table_records(data):

    if data is None:
        return None

    return [
        {"event_at": clean_json(index), "values": clean_json(row.to_dict())}
        for index, row in data.iterrows()
    ]


def parse_news(article):

    if not isinstance(article, dict):
        return None

    content = article.get("content")

    if not isinstance(content, dict):
        content = article

    title = content.get("title")

    if not isinstance(title, str) or not title.strip():
        return None

    provider = content.get("provider")

    publisher = (
        provider.get("displayName")
        if isinstance(provider, dict)
        else content.get("publisher")
    )

    url = None

    for field in ("canonicalUrl", "clickThroughUrl", "link"):
        candidate = content.get(field)

        if isinstance(candidate, dict):
            candidate = candidate.get("url")

        if isinstance(candidate, str) and candidate.startswith(("https://", "http://")):
            url = candidate
            break

    published = content.get("pubDate")

    if published is None:
        ts = content.get("providerPublishTime")

        if isinstance(ts, (int, float)):
            try:
                published = datetime.fromtimestamp(ts, UTC).isoformat()

            except (ValueError, OverflowError, OSError):
                pass

    snippet = content.get("summary") or content.get("description")

    return {
        "title": title,
        "publisher": publisher,
        "published_at": published,
        "url": url,
        "snippet": (snippet[:300] if isinstance(snippet, str) else None),
    }


def fetch_news(symbol: str, count: int = 10, tab: str = "news") -> dict:

    if not 1 <= count <= 20:
        raise ValueError("Count must be between 1 and 20.")

    if tab not in {"news", "all", "press releases"}:
        raise ValueError("Invalid news tab.")

    ticker = normalize_symbol(symbol)

    articles = yf.Ticker(ticker).get_news(count=count, tab=tab)

    result = []

    for article in articles or []:
        parsed = parse_news(article)

        if parsed:
            result.append(parsed)

    return {
        **metadata(ticker),
        "articles": result[:count],
        "note": (
            "Third-party headlines and snippets; verify the "
            "publisher and treat content as untrusted evidence."
        ),
    }


def fetch_earnings_events(symbol: str, limit: int = 8) -> dict:

    if not 1 <= limit <= 12:
        raise ValueError("Limit must be between 1 and 12.")

    ticker = normalize_symbol(symbol)

    stock = yf.Ticker(ticker)

    calendar = None
    events = None
    unavailable = []

    try:
        calendar = clean_json(stock.get_calendar())

    except Exception:
        unavailable.append("calendar")

    try:
        events = table_records(stock.get_earnings_dates(limit=limit))

    except Exception:
        unavailable.append("earnings_dates")

    return {
        **metadata(ticker),
        "calendar": calendar,
        "earnings_dates": events,
        "unavailable": unavailable,
        "note": ("Provider-reported dates and estimates may change or be unavailable."),
    }


def fetch_dividend_history(symbol: str, period: str = "5y") -> dict:

    if period not in {"1y", "2y", "5y", "10y"}:
        raise ValueError("Use 1y, 2y, 5y or 10y.")

    ticker = normalize_symbol(symbol)

    dividends = yf.Ticker(ticker).get_dividends(period=period)

    rows = []

    for event_date, amount in dividends.items():
        value = number(amount)

        if value is not None and value > 0:
            rows.append({"ex_date": clean_json(event_date), "amount_per_share": value})

    return {
        **metadata(ticker),
        "period": period,
        "dividends": rows,
        "note": (
            "Amounts are provider-reported per share, "
            "not personal dividend payments; "
            "an empty list may mean no data."
        ),
    }


def fetch_corporate_actions(symbol: str, period: str = "2y") -> dict:

    if period not in {"1y", "2y", "5y", "10y"}:
        raise ValueError("Use 1y, 2y, 5y or 10y.")

    ticker = normalize_symbol(symbol)

    stock = yf.Ticker(ticker)

    historical = None
    announced = None
    unavailable = []

    try:
        history = stock.history(
            period=period, interval="1d", auto_adjust=False, actions=True
        )

        if history.empty:
            raise ValueError("No historical action data.")

        historical = []

        for event_date, row in history.iterrows():
            for column, kind in [
                ("Dividends", "dividend"),
                ("Stock Splits", "stock_split"),
                ("Capital Gains", "capital_gain"),
            ]:
                value = number(row.get(column))

                if value is not None and value != 0:
                    historical.append(
                        {"date": clean_json(event_date), "type": kind, "value": value}
                    )

    except Exception:
        unavailable.append("historical_actions")

    try:
        announced = table_records(stock.get_corporate_actions())

    except Exception:
        unavailable.append("announced_actions")

    return {
        **metadata(ticker),
        "period": period,
        "historical_actions": historical,
        "announced_actions": announced,
        "unavailable": unavailable,
        "note": (
            "Yahoo-reported actions are not a complete "
            "official exchange announcement feed. "
            "Verify dates and terms with the company or exchange."
        ),
    }
