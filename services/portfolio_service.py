from math import isfinite

YAHOO_SYMBOL_OVERRIDES = {}


def get_latest_quote(ticker: str) -> dict:
    import yfinance as yf

    history = yf.Ticker(ticker).history(period="5d", interval="1d", auto_adjust=False)

    closes = history["Close"].dropna() if "Close" in history else []

    if len(closes) == 0:
        raise ValueError("No daily price available.")

    price = float(closes.iloc[-1])

    if not isfinite(price) or price <= 0:
        raise ValueError("Invalid market price.")

    return {"price": price, "price_date": str(closes.index[-1].date())}


def calculate_portfolio(holdings: list, price_lookup=get_latest_quote) -> dict:

    rows = []

    total_cost = 0.0
    priced_cost = 0.0
    priced_value = 0.0
    unpriced_count = 0

    for holding in holdings:
        symbol = holding["trading_symbol"]
        isin = holding["isin"]
        quantity = int(holding["quantity"])
        average_price = float(holding["average_price"])

        if quantity < 0 or not isfinite(average_price) or average_price < 0:
            raise ValueError(f"Invalid holding data for {symbol}.")

        if quantity == 0:
            continue

        cost = quantity * average_price
        total_cost += cost

        override = YAHOO_SYMBOL_OVERRIDES.get(isin)
        ticker = override or f"{symbol}.NS"

        row = {
            "symbol": symbol,
            "isin": isin,
            "ticker": ticker,
            "ticker_mapping": "manual" if override else "assumed_NSE",
            "quantity": quantity,
            "average_price": average_price,
            "invested_amount": round(cost, 2),
            "price": None,
            "price_date": None,
            "market_value": None,
            "unrealised_pnl": None,
            "return_pct": None,
        }

        try:
            quote = price_lookup(ticker)
            price = float(quote["price"])

            if not isfinite(price) or price <= 0:
                raise ValueError("Invalid market price.")

            value = quantity * price
            pnl = value - cost

            row.update(
                {
                    "price": price,
                    "price_date": quote["price_date"],
                    "market_value": round(value, 2),
                    "unrealised_pnl": round(pnl, 2),
                    "return_pct": (round(pnl / cost * 100, 2) if cost > 0 else None),
                }
            )

            priced_cost += cost
            priced_value += value

        except Exception:
            row["price_error"] = "Price unavailable; excluded from priced totals."

            unpriced_count += 1

        rows.append(row)

    complete = unpriced_count == 0
    pnl = priced_value - priced_cost

    return {
        "currency": "INR",
        "price_source": ("Yahoo Finance latest available daily bar; not live"),
        "valuation_complete": complete,
        "summary": {
            "holdings_count": len(rows),
            "unpriced_count": unpriced_count,
            "invested_amount": round(total_cost, 2),
            "priced_invested_amount": round(priced_cost, 2),
            "priced_market_value": round(priced_value, 2),
            "market_value": (round(priced_value, 2) if complete else None),
            "unrealised_pnl": (round(pnl, 2) if complete else None),
            "return_pct": (
                round(pnl / total_cost * 100, 2)
                if complete and total_cost > 0
                else None
            ),
        },
        "holdings": rows,
    }


def fetch_portfolio() -> dict:
    from services.groww_service import fetch_holdings

    data = fetch_holdings()

    return calculate_portfolio(data["holdings"])
