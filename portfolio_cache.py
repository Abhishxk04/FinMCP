import json
import sqlite3
import time
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "data" / "finmcp.db"

CACHE_DURATION = 300


def initialize_cache():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS portfolio_cache (
                cache_key TEXT PRIMARY KEY,
                data TEXT NOT NULL,
                updated_at REAL NOT NULL
            )
        """)
        conn.commit()


def save_cache(cache_key, data):
    initialize_cache()

    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO portfolio_cache
            (cache_key, data, updated_at)
            VALUES (?, ?, ?)
        """,
            (cache_key, json.dumps(data, allow_nan=False), time.time()),
        )

        conn.commit()


def read_cache(cache_key):
    initialize_cache()

    with closing(sqlite3.connect(DB_PATH)) as conn:
        row = conn.execute(
            """
            SELECT data, updated_at
            FROM portfolio_cache
            WHERE cache_key = ?
        """,
            (cache_key,),
        ).fetchone()

    if row is None:
        return None

    return {"data": json.loads(row[0]), "updated_at": row[1]}


def format_timestamp(timestamp):
    return datetime.fromtimestamp(timestamp, tz=UTC).isoformat()


def get_or_refresh(cache_key, fetch_function, force_refresh=False):

    cached = read_cache(cache_key)

    if cached and not force_refresh:
        age = time.time() - cached["updated_at"]

        if 0 <= age < CACHE_DURATION:
            return {
                "status": "cached",
                "data": cached["data"],
                "last_sync": format_timestamp(cached["updated_at"]),
            }

    try:
        data = fetch_function()

        if data is None or (isinstance(data, dict) and "error" in data):
            raise ValueError("Data fetch failed")

        save_cache(cache_key, data)

        return {
            "status": "refreshed",
            "data": data,
            "last_sync": format_timestamp(time.time()),
        }

    except Exception:
        if cached:
            return {
                "status": "stale",
                "warning": "Refresh failed. Showing cached data.",
                "data": cached["data"],
                "last_sync": format_timestamp(cached["updated_at"]),
            }

        return {"status": "error", "error": "Unable to retrieve data."}
