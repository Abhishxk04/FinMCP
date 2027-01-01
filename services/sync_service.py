from datetime import UTC, datetime

from database.db import now_iso, read_cache, save_cache
from services.groww_service import (
    GrowwAPIError,
    fetch_balance,
    fetch_holdings,
    fetch_positions,
)
from services.portfolio_service import calculate_portfolio

CACHE_TTL = 300  # Five minutes


def is_fresh(record):

    timestamp = datetime.fromisoformat(record["fetched_at"])

    age = (datetime.now(UTC) - timestamp).total_seconds()

    return 0 <= age < CACHE_TTL


def with_sync(record, status):

    return {
        **record["data"],
        "_sync": {
            "status": status,
            "fetched_at": record["fetched_at"],
            "stale": status == "stale",
        },
    }


def cached_account_data(key, loader, force=False):

    record = read_cache(key)

    if record and not force and is_fresh(record):
        return with_sync(record, "cached")

    try:
        data = loader()

    except GrowwAPIError:
        if record:
            return with_sync(record, "stale")

        raise

    return with_sync(save_cache(key, data), "fresh")


def get_cached_holdings(force=False):

    return cached_account_data("holdings", fetch_holdings, force)


def get_cached_balance(force=False):

    return cached_account_data("balance", fetch_balance, force)


def get_cached_positions(segment="CASH", force=False):

    if segment not in {"CASH", "FNO"}:
        raise ValueError("Segment must be CASH or FNO.")

    return cached_account_data(
        f"positions:{segment}", lambda: fetch_positions(segment), force
    )


def get_cached_portfolio(force=False):

    holdings = get_cached_holdings(force)
    holdings_sync = holdings["_sync"]

    record = read_cache("portfolio")

    same_holdings = (
        record
        and record["data"]["holdings_sync"]["fetched_at"] == holdings_sync["fetched_at"]
    )

    if same_holdings and holdings_sync["stale"]:
        return {**with_sync(record, "stale"), "holdings_sync": holdings_sync}

    if same_holdings and not force and is_fresh(record):
        return {**with_sync(record, "cached"), "holdings_sync": holdings_sync}

    portfolio = calculate_portfolio(holdings["holdings"])

    portfolio["holdings_sync"] = holdings_sync
    portfolio["calculated_at"] = now_iso()

    if holdings_sync["stale"]:
        return {
            **portfolio,
            "_sync": {"status": "stale", "stale": True, "fetched_at": None},
        }

    return with_sync(save_cache("portfolio", portfolio, snapshot=True), "fresh")


def sync_portfolio_data():

    result = {}

    loaders = {
        "portfolio": lambda: get_cached_portfolio(force=True),
        "balance": lambda: get_cached_balance(force=True),
        "positions": lambda: get_cached_positions(force=True),
    }

    for name, loader in loaders.items():
        try:
            result[name] = loader()

        except GrowwAPIError as exc:
            result[name] = {"error": str(exc)}

    return result
