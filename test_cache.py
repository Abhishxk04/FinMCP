from pathlib import Path
from tempfile import TemporaryDirectory

import portfolio_cache as cache


def mock_portfolio():
    return [{"symbol": "RELIANCE", "quantity": 10}]


def failed_request():
    raise ConnectionError("Brokerage unavailable")


with TemporaryDirectory() as folder:
    cache.DB_PATH = Path(folder) / "test.db"

    first = cache.get_or_refresh("test_holdings", mock_portfolio)

    second = cache.get_or_refresh("test_holdings", mock_portfolio)

    third = cache.get_or_refresh("test_holdings", failed_request, force_refresh=True)

    assert first["status"] == "refreshed"
    assert second["status"] == "cached"
    assert third["status"] == "stale"

    print("All cache tests passed.")
