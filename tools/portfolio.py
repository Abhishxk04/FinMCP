from database.db import read_history
from services.groww_service import fetch_order_details, fetch_orders, fetch_trades
from services.research_service import research_portfolio
from services.risk_service import fetch_portfolio_risk, fetch_portfolio_volatility
from services.sync_service import (
    get_cached_balance,
    get_cached_holdings,
    get_cached_portfolio,
    get_cached_positions,
    sync_portfolio_data,
)


def register_portfolio_tools(mcp):

    @mcp.tool()
    def get_holdings(force: bool = False) -> dict:
        """
        Retrieve current Groww stock holdings.
        Automatically refresh stale data.
        """

        return get_cached_holdings(force)

    @mcp.tool()
    def get_balance(force: bool = False) -> dict:
        """
        Retrieve available cash and trading margin in INR.
        """

        return get_cached_balance(force)

    @mcp.tool()
    def get_positions(segment: str = "CASH", force: bool = False) -> dict:
        """
        Retrieve current Groww trading positions.
        Supported segments: CASH and FNO.
        """

        return get_cached_positions(segment, force)

    @mcp.tool()
    def get_orders(segment: str = "CASH", page: int = 0, page_size: int = 100) -> dict:
        """
        Retrieve today's Groww orders, including
        open, pending and executed orders.
        """

        return fetch_orders(segment, page, page_size)

    @mcp.tool()
    def get_order_details(order_id: str, segment: str = "CASH") -> dict:
        """
        Retrieve details of a specific Groww order.
        """

        return fetch_order_details(order_id, segment)

    @mcp.tool()
    def get_trades(
        order_id: str, segment: str = "CASH", page: int = 0, page_size: int = 50
    ) -> dict:
        """
        Retrieve executed trades associated with
        a specific Groww order.
        """

        return fetch_trades(order_id, segment, page, page_size)

    @mcp.tool()
    def get_portfolio(force: bool = False) -> dict:
        """
        Retrieve Groww holdings with estimated market values,
        invested amounts and unrealised returns using
        Yahoo Finance daily prices.
        """

        return get_cached_portfolio(force)

    @mcp.tool()
    def get_profit_loss(force: bool = False) -> dict:
        """
        Retrieve estimated unrealised portfolio profits,
        losses and percentage returns.
        """

        portfolio = get_cached_portfolio(force)

        return {
            "currency": portfolio["currency"],
            "price_source": portfolio["price_source"],
            "valuation_complete": portfolio["valuation_complete"],
            "_sync": portfolio["_sync"],
            "holdings_sync": portfolio["holdings_sync"],
            **portfolio["summary"],
        }

    @mcp.tool()
    def sync_portfolio() -> dict:
        """
        Force refresh portfolio, balance and cash positions,
        bypassing the normal five-minute cache lifetime.
        """

        return sync_portfolio_data()

    @mcp.tool()
    def get_portfolio_history(limit: int = 30) -> list:
        """
        Retrieve historical portfolio valuation snapshots
        from oldest to newest.

        The limit represents the number of snapshots,
        not the number of days.
        """

        return read_history(limit)

    @mcp.tool()
    def get_portfolio_risk(force: bool = False) -> dict:
        """
        Analyse holdings concentration, individual stock
        exposure, sector allocation and diversification.

        Returns data coverage and freshness information.
        """

        return fetch_portfolio_risk(force)

    @mcp.tool()
    def get_portfolio_volatility(force: bool = False) -> dict:
        """
        Estimate historical annualised portfolio volatility
        using daily adjusted prices and current stock weights.
        """

        return fetch_portfolio_volatility(force)

    @mcp.tool()
    def analyse_portfolio(
        force: bool = False, max_stocks: int = 5, include_news: bool = False
    ) -> dict:
        """
        Analyse the user's portfolio, available balance,
        concentration risk, sector exposure and individual
        stock fundamentals and technical indicators.

        Reports stale data, missing prices and holdings
        outside the research limit.
        """

        return research_portfolio(
            force=force, max_stocks=max_stocks, include_news=include_news
        )
