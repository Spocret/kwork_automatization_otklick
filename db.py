"""
SQLite database manager for processed Kwork orders.
Prevents duplicate replies by tracking order_id.
"""
import logging
import sqlite3
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

TABLE_PROCESSED = "processed_orders"
TABLE_NOTIFIED = "notified_orders"
CREATE_PROCESSED = """
CREATE TABLE IF NOT EXISTS processed_orders (
    order_id TEXT PRIMARY KEY,
    title TEXT,
    url TEXT,
    budget TEXT,
    processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""
CREATE_NOTIFIED = """
CREATE TABLE IF NOT EXISTS notified_orders (
    order_id TEXT PRIMARY KEY,
    notified_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""


class DatabaseManager:
    """Manages SQLite persistence for processed order IDs."""

    def __init__(self, db_path: str) -> None:
        self._db_path = Path(db_path)
        self._conn: Optional[sqlite3.Connection] = None

    def connect(self) -> None:
        """Open connection and ensure table exists."""
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self._db_path))
        self._conn.execute(CREATE_PROCESSED)
        self._conn.execute(CREATE_NOTIFIED)
        self._conn.commit()

    def close(self) -> None:
        """Close the connection if open."""
        if self._conn:
            try:
                self._conn.close()
            except Exception as e:
                logger.warning("Error closing DB connection: %s", e)
            self._conn = None

    def ensure_table(self) -> None:
        """Create tables if not exist. Call after connect()."""
        if not self._conn:
            self.connect()
        self._conn.execute(CREATE_PROCESSED)
        self._conn.execute(CREATE_NOTIFIED)
        self._conn.commit()

    def is_processed(self, order_id: str) -> bool:
        """Return True if order_id exists in processed_orders."""
        if not self._conn:
            self.connect()
        cur = self._conn.execute(
            "SELECT 1 FROM processed_orders WHERE order_id = ? LIMIT 1",
            (order_id,),
        )
        return cur.fetchone() is not None

    def mark_processed(self, order_id: str, title: str, url: str, budget: str) -> None:
        """Insert a processed order. Idempotent: IntegrityError is logged, not raised."""
        if not self._conn:
            self.connect()
        try:
            self._conn.execute(
                """
                INSERT INTO processed_orders (order_id, title, url, budget)
                VALUES (?, ?, ?, ?)
                """,
                (order_id, title, url, budget),
            )
            self._conn.commit()
        except sqlite3.IntegrityError as e:
            logger.debug("Order %s already in DB: %s", order_id, e)

    def is_notified(self, order_id: str) -> bool:
        """Return True if order_id was already sent to Telegram (no duplicate)."""
        if not self._conn:
            self.connect()
        cur = self._conn.execute(
            "SELECT 1 FROM notified_orders WHERE order_id = ? LIMIT 1",
            (order_id,),
        )
        return cur.fetchone() is not None

    def mark_notified(self, order_id: str) -> None:
        """Mark order as already sent to Telegram."""
        if not self._conn:
            self.connect()
        try:
            self._conn.execute(
                "INSERT INTO notified_orders (order_id) VALUES (?)",
                (order_id,),
            )
            self._conn.commit()
        except sqlite3.IntegrityError:
            pass

    def __enter__(self) -> "DatabaseManager":
        self.connect()
        return self

    def __exit__(self, *args: object) -> None:
        self.close()
