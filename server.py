import yfinance as yf
from fastmcp import FastMCP

from tools.market import register_market_tools
from tools.portfolio import register_portfolio_tools

mcp = FastMCP("FinMCP")


@mcp.tool()
def get_stock_price(symbol: str) -> dict:
    """Get the latest available closing price of a stock."""

    stock = yf.Ticker(symbol)
    history = stock.history(period="5d")

    if history.empty:
        return {"error": "Stock data not found"}

    return {
        "symbol": symbol,
        "price": round(float(history["Close"].iloc[-1]), 2),
        "date": str(history.index[-1].date()),
    }


register_portfolio_tools(mcp)
register_market_tools(mcp)


if __name__ == "__main__":
    mcp.run(transport="stdio")
