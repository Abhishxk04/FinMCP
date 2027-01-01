import json
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "portfolio.db"


def now_iso():
    return datetime.now(UTC).isoformat()


@contextmanager
def connection():

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(DB_PATH)

    try:
        with conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS cache (
                    key TEXT PRIMARY KEY,
                    data TEXT NOT NULL,
                    fetched_at TEXT NOT NULL
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS portfolio_snapshots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    data TEXT NOT NULL,
                    fetched_at TEXT NOT NULL
                )
            """)

            yield conn

    finally:
        conn.close()


def read_cache(key: str):

    with connection() as conn:
        row = conn.execute(
            "SELECT data, fetched_at FROM cache WHERE key = ?", (key,)
        ).fetchone()

    if row is None:
        return None

    return {"data": json.loads(row[0]), "fetched_at": row[1]}


def save_cache(key: str, data: dict, snapshot: bool = False):

    timestamp = now_iso()
    encoded = json.dumps(data, allow_nan=False)

    with connection() as conn:
        conn.execute(
            """
            INSERT INTO cache (key, data, fetched_at)
            VALUES (?, ?, ?)

            ON CONFLICT(key) DO UPDATE SET
                data = excluded.data,
                fetched_at = excluded.fetched_at
        """,
            (key, encoded, timestamp),
        )

        if snapshot:
            conn.execute(
                """
                INSERT INTO portfolio_snapshots
                (data, fetched_at)
                VALUES (?, ?)
                """,
                (encoded, timestamp),
            )

    return {"data": data, "fetched_at": timestamp}


def read_history(limit: int = 30):

    if not 1 <= limit <= 1000:
        raise ValueError("Limit must be between 1 and 1000.")

    with connection() as conn:
        rows = conn.execute(
            """
            SELECT data, fetched_at
            FROM portfolio_snapshots
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    result = []

    for encoded, timestamp in rows:
        portfolio = json.loads(encoded)

        result.append(
            {
                "snapshot_at": timestamp,
                "valuation_complete": portfolio["valuation_complete"],
                **portfolio["summary"],
            }
        )

    return result[::-1]
