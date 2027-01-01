from math import isfinite, sqrt

import pandas as pd


def calculate_exposure(portfolio: dict, sector_lookup=None) -> dict:

    grouped = {}
    missing = []

    for holding in portfolio["holdings"]:
        value = holding.get("market_value")

        if value is None or not isfinite(value) or value <= 0:
            missing.append(holding["symbol"])
            continue

        key = holding.get("isin") or holding["ticker"]

        if key not in grouped:
            grouped[key] = {
                "key": key,
                "symbol": holding["symbol"],
                "ticker": holding["ticker"],
                "ticker_mapping": holding.get("ticker_mapping"),
                "market_value": 0.0,
            }

        grouped[key]["market_value"] += value

    stocks = sorted(grouped.values(), key=lambda x: x["market_value"], reverse=True)

    total = sum(row["market_value"] for row in stocks)

    sectors = {}
    weights = []

    for row in stocks:
        weight = row["market_value"] / total

        weights.append(weight)

        row["weight_pct"] = round(weight * 100, 2)

        sector = "Unknown"

        if sector_lookup:
            try:
                sector = sector_lookup(row["ticker"]) or "Unknown"

            except Exception:
                pass

        row["sector"] = sector

        sectors[sector] = sectors.get(sector, 0) + weight

    hhi = sum(w**2 for w in weights)

    complete = bool(portfolio.get("valuation_complete")) and not missing

    stale = bool(
        portfolio.get("_sync", {}).get("stale")
        or portfolio.get("holdings_sync", {}).get("stale")
    )

    return {
        "scope": ("Priced equity holdings only; excludes cash and positions"),
        "valuation_complete": complete,
        "stale": stale,
        "portfolio_sync": portfolio.get("_sync"),
        "holdings_sync": portfolio.get("holdings_sync"),
        "price_dates": sorted(
            {h["price_date"] for h in portfolio["holdings"] if h.get("price_date")}
        ),
        "priced_market_value": round(total, 2),
        "unpriced_symbols": missing,
        "holdings": stocks,
        "sector_allocation": [
            {"sector": sector, "weight_pct": round(weight * 100, 2)}
            for sector, weight in sorted(
                sectors.items(), key=lambda x: x[1], reverse=True
            )
        ],
        "concentration": {
            "largest_holding_pct": (round(weights[0] * 100, 2) if weights else None),
            "top_3_holdings_pct": (
                round(sum(weights[:3]) * 100, 2) if weights else None
            ),
            "hhi": (round(hhi, 4) if weights else None),
            "effective_holdings": (round(1 / hhi, 2) if hhi else None),
            "unknown_sector_pct": (
                round(sectors.get("Unknown", 0) * 100, 2) if weights else None
            ),
        },
    }


def estimate_volatility(portfolio: dict, history_lookup) -> dict:

    risk = calculate_exposure(portfolio)

    stocks = risk["holdings"]

    if not risk["valuation_complete"] or risk["stale"] or not stocks:
        raise ValueError("Complete, non-stale priced holdings are required.")

    if len(stocks) > 20:
        raise ValueError("This version supports up to 20 holdings for volatility.")

    histories = {}
    weights = {}
    missing = []

    total = sum(row["market_value"] for row in stocks)

    for row in stocks:
        try:
            data = history_lookup(row["ticker"])

            df = pd.DataFrame(data["bars"])

            prices = pd.Series(
                pd.to_numeric(df["adjusted_close"], errors="coerce").to_numpy(),
                index=pd.to_datetime(df["date"]),
            )

            prices = prices.sort_index()

            prices = prices[~prices.index.duplicated(keep="last")]

            prices = prices.where(prices.map(lambda p: isfinite(p) and p > 0))

            if prices.count() < 31:
                raise ValueError("Insufficient history.")

            histories[row["key"]] = prices

            weights[row["key"]] = row["market_value"] / total

        except Exception:
            missing.append(row["ticker"])

    if missing:
        return {
            "annualized_volatility_pct": None,
            "error": "Insufficient adjusted price history.",
            "unavailable_symbols": missing,
        }

    prices = pd.concat(histories, axis=1).sort_index()

    returns = prices.pct_change(fill_method=None).dropna()

    if len(returns) < 30:
        return {
            "annualized_volatility_pct": None,
            "error": "Fewer than 30 aligned daily returns.",
        }

    portfolio_returns = returns.mul(pd.Series(weights), axis=1).sum(axis=1)

    volatility = portfolio_returns.std(ddof=1) * sqrt(252) * 100

    return {
        "annualized_volatility_pct": round(float(volatility), 2),
        "observations": len(returns),
        "first_return_date": str(returns.index[0].date()),
        "last_return_date": str(returns.index[-1].date()),
        "method": (
            "Historical daily adjusted returns; "
            "constant current weights; 252 sessions/year"
        ),
        "portfolio_sync": portfolio.get("_sync"),
        "holdings_sync": portfolio.get("holdings_sync"),
    }


def fetch_sector(symbol: str):

    from services.market_service import fetch_fundamentals

    data = fetch_fundamentals(symbol)

    return data.get("sector")


def fetch_portfolio_risk(force=False) -> dict:

    from services.sync_service import get_cached_portfolio

    portfolio = get_cached_portfolio(force)

    return calculate_exposure(portfolio, sector_lookup=fetch_sector)


def fetch_portfolio_volatility(force=False) -> dict:

    from services.market_service import fetch_history
    from services.sync_service import get_cached_portfolio

    portfolio = get_cached_portfolio(force)

    return estimate_volatility(
        portfolio,
        history_lookup=lambda symbol: fetch_history(
            symbol=symbol, period="1y", interval="1d", limit=250
        ),
    )
