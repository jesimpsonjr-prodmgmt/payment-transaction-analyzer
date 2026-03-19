"""Database connection handling for SQLite and PostgreSQL."""
from __future__ import annotations

import logging
import os
import sqlite3
from contextlib import contextmanager
from typing import Generator

import pandas as pd

logger = logging.getLogger(__name__)

SQLITE_PATH = os.getenv("SQLITE_PATH", "payments.db")

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS transactions (
    transaction_id TEXT PRIMARY KEY,
    merchant_id    TEXT NOT NULL,
    merchant_name  TEXT,
    mcc_code       TEXT NOT NULL,
    amount         DECIMAL(10,2) NOT NULL,
    currency       TEXT DEFAULT 'USD',
    card_type      TEXT,
    entry_mode     TEXT,
    transaction_type TEXT,
    status         TEXT NOT NULL,
    decline_code   TEXT,
    processor      TEXT,
    created_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS chargebacks (
    chargeback_id  TEXT PRIMARY KEY,
    transaction_id TEXT REFERENCES transactions(transaction_id),
    reason_code    TEXT NOT NULL,
    reason_description TEXT,
    amount         DECIMAL(10,2) NOT NULL,
    status         TEXT,
    created_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS mcc_codes (
    mcc_code    TEXT PRIMARY KEY,
    description TEXT,
    category    TEXT
);
"""


def get_connection(db: str = "sqlite") -> "DBConnection":
    """Return the appropriate DB connection wrapper."""
    if db == "postgres":
        return PostgresConnection()
    return SQLiteConnection(SQLITE_PATH)


class DBConnection:
    """Base DB connection interface."""

    def init_schema(self) -> None:
        raise NotImplementedError

    def execute_df(self, query: str, params: tuple = ()) -> pd.DataFrame:
        raise NotImplementedError

    def execute(self, query: str, params: tuple = ()) -> None:
        raise NotImplementedError

    def executemany(self, query: str, rows: list) -> None:
        raise NotImplementedError

    def table_exists(self, table: str) -> bool:
        raise NotImplementedError


class SQLiteConnection(DBConnection):
    def __init__(self, path: str = SQLITE_PATH):
        self.path = path

    @contextmanager
    def _conn(self) -> Generator[sqlite3.Connection, None, None]:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_schema(self) -> None:
        with self._conn() as conn:
            conn.executescript(SCHEMA_SQL)
        logger.info("SQLite schema initialized at %s", self.path)

    def execute_df(self, query: str, params: tuple = ()) -> pd.DataFrame:
        with sqlite3.connect(self.path) as conn:
            return pd.read_sql_query(query, conn, params=params)

    def execute(self, query: str, params: tuple = ()) -> None:
        with self._conn() as conn:
            conn.execute(query, params)

    def executemany(self, query: str, rows: list) -> None:
        with self._conn() as conn:
            conn.executemany(query, rows)

    def table_exists(self, table: str) -> bool:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table,)
            ).fetchone()
        return row is not None


class PostgresConnection(DBConnection):
    def __init__(self):
        self._url = os.getenv("DATABASE_URL")
        if not self._url:
            raise ValueError("DATABASE_URL environment variable is required for PostgreSQL mode.")

    def _engine(self):
        try:
            from sqlalchemy import create_engine
            return create_engine(self._url)
        except ImportError:
            raise SystemExit("sqlalchemy is required for PostgreSQL. Run: pip install sqlalchemy psycopg2-binary")

    def init_schema(self) -> None:
        engine = self._engine()
        with engine.connect() as conn:
            conn.execute(SCHEMA_SQL)

    def execute_df(self, query: str, params: tuple = ()) -> pd.DataFrame:
        return pd.read_sql_query(query, self._engine(), params=params)

    def execute(self, query: str, params: tuple = ()) -> None:
        engine = self._engine()
        with engine.connect() as conn:
            conn.execute(query, params)

    def executemany(self, query: str, rows: list) -> None:
        engine = self._engine()
        with engine.connect() as conn:
            conn.execute(query, rows)

    def table_exists(self, table: str) -> bool:
        df = self.execute_df(
            "SELECT table_name FROM information_schema.tables WHERE table_name = %s", (table,)
        )
        return not df.empty
