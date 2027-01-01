import os
import re
from pathlib import Path

import httpx
from dotenv import dotenv_values

BASE_DIR = Path(__file__).resolve().parent.parent
BASE_URL = "https://api.groww.in"


class GrowwAPIError(RuntimeError):
    pass


class GrowwClient:
    def __init__(self, access_token: str, transport=None):

        if not access_token.strip():
            raise GrowwAPIError("Set GROWW_ACCESS_TOKEN in your .env file.")

        self.headers = {
            "Authorization": f"Bearer {access_token.strip()}",
            "Accept": "application/json",
            "X-API-VERSION": "1.0",
        }

        self.transport = transport

    def _get(self, path: str, params: dict | None = None) -> dict:

        try:
            with httpx.Client(
                base_url=BASE_URL,
                headers=self.headers,
                timeout=10.0,
                follow_redirects=False,
                transport=self.transport,
            ) as client:
                response = client.get(path, params=params)

        except httpx.RequestError:
            raise GrowwAPIError("Unable to connect to Groww.") from None

        if response.status_code in (401, 403):
            raise GrowwAPIError(
                "Groww authorization failed. Check token and API access."
            )

        if response.status_code == 429:
            raise GrowwAPIError("Groww rate limit reached. Try again later.")

        if not response.is_success:
            raise GrowwAPIError(f"Groww HTTP error: {response.status_code}")

        try:
            data = response.json()

        except ValueError:
            raise GrowwAPIError("Groww returned invalid JSON.") from None

        if not isinstance(data, dict) or data.get("status") != "SUCCESS":
            raise GrowwAPIError("Groww reported an unsuccessful request.")

        payload = data.get("payload")

        if not isinstance(payload, dict):
            raise GrowwAPIError("Unexpected Groww response format.")

        return payload

    def get_holdings(self) -> dict:
        return self._get("/v1/holdings/user")

    def get_balance(self) -> dict:
        return self._get("/v1/margins/detail/user")

    def get_positions(self, segment: str = "CASH") -> dict:

        if segment not in {"CASH", "FNO"}:
            raise ValueError("Segment must be CASH or FNO.")

        return self._get("/v1/positions/user", {"segment": segment})

    def _validate_segment(self, segment: str):

        if segment not in {"CASH", "FNO"}:
            raise ValueError("Segment must be CASH or FNO.")

    def _validate_order_id(self, order_id: str):

        if not re.fullmatch(r"[A-Za-z0-9_-]+", order_id):
            raise ValueError("Invalid Groww order ID.")

    def get_orders(
        self, segment: str = "CASH", page: int = 0, page_size: int = 100
    ) -> dict:

        self._validate_segment(segment)

        if page < 0 or not 1 <= page_size <= 100:
            raise ValueError("Use page >= 0 and page_size from 1 to 100.")

        return self._get(
            "/v1/order/list", {"segment": segment, "page": page, "page_size": page_size}
        )

    def get_order_details(self, order_id: str, segment: str = "CASH") -> dict:

        self._validate_segment(segment)
        self._validate_order_id(order_id)

        return self._get(f"/v1/order/detail/{order_id}", {"segment": segment})

    def get_trades(
        self, order_id: str, segment: str = "CASH", page: int = 0, page_size: int = 50
    ) -> dict:

        self._validate_segment(segment)
        self._validate_order_id(order_id)

        if page < 0 or not 1 <= page_size <= 50:
            raise ValueError("Use page >= 0 and page_size from 1 to 50.")

        return self._get(
            f"/v1/order/trades/{order_id}",
            {"segment": segment, "page": page, "page_size": page_size},
        )


def get_groww_client() -> GrowwClient:

    config = dotenv_values(BASE_DIR / ".env")

    token = os.getenv("GROWW_ACCESS_TOKEN") or config.get("GROWW_ACCESS_TOKEN")

    return GrowwClient(token or "")


def fetch_holdings() -> dict:
    return get_groww_client().get_holdings()


def fetch_balance() -> dict:
    return get_groww_client().get_balance()


def fetch_positions(segment: str = "CASH") -> dict:
    return get_groww_client().get_positions(segment)


def fetch_orders(segment: str = "CASH", page: int = 0, page_size: int = 100) -> dict:

    return get_groww_client().get_orders(segment, page, page_size)


def fetch_order_details(order_id: str, segment: str = "CASH") -> dict:

    return get_groww_client().get_order_details(order_id, segment)


def fetch_trades(
    order_id: str, segment: str = "CASH", page: int = 0, page_size: int = 50
) -> dict:

    return get_groww_client().get_trades(order_id, segment, page, page_size)
