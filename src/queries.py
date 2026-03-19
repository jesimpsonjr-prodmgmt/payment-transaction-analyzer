"""SQL query functions for payment transaction analysis."""
from __future__ import annotations

import pandas as pd

from src.database import DBConnection


def _period_filter(period: str) -> str:
    """Convert a period string like '30d' or '90d' to a SQLite date filter."""
    days = period.rstrip("d")
    return f"date('now', '-{days} days')"


def summary_stats(db: DBConnection, period: str = "30d",
                  mcc_code: str = None, merchant: str = None) -> pd.DataFrame:
    """Overall transaction summary for the period."""
    where = [f"created_at >= {_period_filter(period)}"]
    if mcc_code:
        where.append(f"mcc_code = '{mcc_code}'")
    if merchant:
        where.append(f"LOWER(merchant_name) LIKE LOWER('%{merchant}%')")
    where_clause = " AND ".join(where)

    return db.execute_df(f"""
        SELECT
            COUNT(*)                                                       AS total_transactions,
            SUM(amount)                                                    AS total_volume,
            ROUND(AVG(amount), 2)                                          AS avg_transaction,
            ROUND(100.0 * SUM(CASE WHEN status = 'approved' THEN 1 ELSE 0 END) / COUNT(*), 2) AS auth_rate,
            ROUND(100.0 * SUM(CASE WHEN status = 'declined' THEN 1 ELSE 0 END) / COUNT(*), 2) AS decline_rate
        FROM transactions
        WHERE {where_clause}
    """)


def auth_by_card_type(db: DBConnection, period: str = "30d") -> pd.DataFrame:
    """Authorization rate and volume broken down by card type."""
    return db.execute_df(f"""
        SELECT
            card_type,
            COUNT(*)                                                                           AS total_transactions,
            ROUND(SUM(amount), 2)                                                              AS total_volume,
            ROUND(100.0 * SUM(CASE WHEN status = 'approved' THEN 1 ELSE 0 END) / COUNT(*), 2) AS auth_rate
        FROM transactions
        WHERE created_at >= {_period_filter(period)}
        GROUP BY card_type
        ORDER BY total_transactions DESC
    """)


def auth_by_entry_mode(db: DBConnection, period: str = "30d") -> pd.DataFrame:
    """Authorization rate broken down by entry mode."""
    return db.execute_df(f"""
        SELECT
            entry_mode,
            COUNT(*)                                                                           AS total_transactions,
            ROUND(100.0 * SUM(CASE WHEN status = 'approved' THEN 1 ELSE 0 END) / COUNT(*), 2) AS auth_rate
        FROM transactions
        WHERE created_at >= {_period_filter(period)}
        GROUP BY entry_mode
        ORDER BY auth_rate DESC
    """)


def auth_by_mcc_category(db: DBConnection, period: str = "30d") -> pd.DataFrame:
    """Authorization rate by MCC category (join with mcc_codes reference table)."""
    return db.execute_df(f"""
        SELECT
            m.category,
            COUNT(*)                                                                           AS total_transactions,
            ROUND(100.0 * SUM(CASE WHEN t.status = 'approved' THEN 1 ELSE 0 END) / COUNT(*), 2) AS auth_rate
        FROM transactions t
        JOIN mcc_codes m ON t.mcc_code = m.mcc_code
        WHERE t.created_at >= {_period_filter(period)}
        GROUP BY m.category
        ORDER BY total_transactions DESC
    """)


def top_decline_codes(db: DBConnection, period: str = "30d", limit: int = 10) -> pd.DataFrame:
    """Top decline codes with counts and percentage share."""
    return db.execute_df(f"""
        SELECT
            decline_code,
            COUNT(*)                                                                  AS decline_count,
            ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER(), 2)                        AS percentage
        FROM transactions
        WHERE status = 'declined'
          AND created_at >= {_period_filter(period)}
        GROUP BY decline_code
        ORDER BY decline_count DESC
        LIMIT {limit}
    """)


def chargeback_summary(db: DBConnection, period: str = "30d") -> pd.DataFrame:
    """Overall chargeback count, rate, and win rate."""
    return db.execute_df(f"""
        SELECT
            COUNT(DISTINCT c.chargeback_id)                                                    AS total_chargebacks,
            COUNT(DISTINCT t.transaction_id)                                                   AS approved_transactions,
            ROUND(100.0 * COUNT(DISTINCT c.chargeback_id) /
                  NULLIF(COUNT(DISTINCT t.transaction_id), 0), 3)                              AS chargeback_rate,
            ROUND(100.0 * SUM(CASE WHEN c.status = 'won' THEN 1 ELSE 0 END) /
                  NULLIF(COUNT(DISTINCT c.chargeback_id), 0), 1)                               AS win_rate
        FROM transactions t
        LEFT JOIN chargebacks c ON t.transaction_id = c.transaction_id
        WHERE t.status = 'approved'
          AND t.created_at >= {_period_filter(period)}
    """)


def chargeback_by_reason(db: DBConnection, period: str = "30d") -> pd.DataFrame:
    """Chargebacks grouped by reason code."""
    return db.execute_df(f"""
        SELECT
            c.reason_code,
            c.reason_description,
            COUNT(*)                                                                  AS count,
            ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER(), 1)                        AS percentage
        FROM chargebacks c
        JOIN transactions t ON c.transaction_id = t.transaction_id
        WHERE t.created_at >= {_period_filter(period)}
        GROUP BY c.reason_code, c.reason_description
        ORDER BY count DESC
        LIMIT 10
    """)


def chargeback_by_mcc(db: DBConnection, period: str = "30d") -> pd.DataFrame:
    """Chargeback rate by MCC category."""
    return db.execute_df(f"""
        SELECT
            m.category,
            COUNT(DISTINCT t.transaction_id)                                                   AS transactions,
            COUNT(DISTINCT c.chargeback_id)                                                    AS chargebacks,
            ROUND(100.0 * COUNT(DISTINCT c.chargeback_id) /
                  NULLIF(COUNT(DISTINCT t.transaction_id), 0), 3)                              AS chargeback_rate
        FROM transactions t
        JOIN mcc_codes m ON t.mcc_code = m.mcc_code
        LEFT JOIN chargebacks c ON t.transaction_id = c.transaction_id
        WHERE t.status = 'approved'
          AND t.created_at >= {_period_filter(period)}
        GROUP BY m.category
        ORDER BY chargeback_rate DESC
    """)


def volume_by_card_type(db: DBConnection, period: str = "30d") -> pd.DataFrame:
    """Transaction volume and count by card type."""
    return db.execute_df(f"""
        SELECT
            card_type,
            COUNT(*)                  AS transactions,
            ROUND(SUM(amount), 2)     AS volume,
            ROUND(AVG(amount), 2)     AS avg_amount
        FROM transactions
        WHERE status = 'approved'
          AND created_at >= {_period_filter(period)}
        GROUP BY card_type
        ORDER BY volume DESC
    """)


def top_merchants(db: DBConnection, period: str = "30d", limit: int = 10) -> pd.DataFrame:
    """Top merchants by approved transaction volume."""
    return db.execute_df(f"""
        SELECT
            merchant_name,
            COUNT(*)               AS transactions,
            ROUND(SUM(amount), 2)  AS volume,
            ROUND(AVG(amount), 2)  AS avg_ticket
        FROM transactions
        WHERE status = 'approved'
          AND created_at >= {_period_filter(period)}
        GROUP BY merchant_name
        ORDER BY volume DESC
        LIMIT {limit}
    """)


def daily_trend(db: DBConnection, period: str = "30d") -> pd.DataFrame:
    """Daily transaction count, volume, and auth rate with 7-day moving average."""
    return db.execute_df(f"""
        SELECT
            DATE(created_at)                                                                   AS date,
            COUNT(*)                                                                           AS transactions,
            ROUND(SUM(amount), 2)                                                              AS volume,
            ROUND(100.0 * SUM(CASE WHEN status = 'approved' THEN 1 ELSE 0 END) / COUNT(*), 2) AS auth_rate
        FROM transactions
        WHERE created_at >= {_period_filter(period)}
        GROUP BY DATE(created_at)
        ORDER BY date
    """)
