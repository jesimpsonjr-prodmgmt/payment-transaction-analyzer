"""Metric calculation helpers that operate on pandas DataFrames."""
from __future__ import annotations

import pandas as pd


def compute_auth_rate(df: pd.DataFrame) -> float:
    """Compute authorization rate from a DataFrame with a 'status' column."""
    if df.empty or "status" not in df.columns:
        return 0.0
    total = len(df)
    approved = (df["status"] == "approved").sum()
    return round(100.0 * approved / total, 2) if total > 0 else 0.0


def compute_decline_rate(df: pd.DataFrame) -> float:
    """Compute decline rate from a DataFrame with a 'status' column."""
    if df.empty or "status" not in df.columns:
        return 0.0
    total = len(df)
    declined = (df["status"] == "declined").sum()
    return round(100.0 * declined / total, 2) if total > 0 else 0.0


def compute_chargeback_rate(approved_count: int, chargeback_count: int) -> float:
    """Compute chargeback rate as a percentage of approved transactions."""
    if approved_count == 0:
        return 0.0
    return round(100.0 * chargeback_count / approved_count, 3)


def add_moving_average(df: pd.DataFrame, column: str, window: int = 7) -> pd.DataFrame:
    """Add a rolling moving average column to a time-series DataFrame."""
    df = df.copy()
    df[f"{column}_ma{window}"] = df[column].rolling(window=window, min_periods=1).mean().round(2)
    return df


def top_n_by(df: pd.DataFrame, value_col: str, n: int = 10) -> pd.DataFrame:
    """Return top-N rows sorted descending by value_col."""
    return df.nlargest(n, value_col).reset_index(drop=True)


def format_currency(value: float) -> str:
    """Format a float as a USD currency string."""
    return f"${value:,.2f}"


def format_percentage(value: float, decimals: int = 2) -> str:
    """Format a float as a percentage string."""
    return f"{value:.{decimals}f}%"


def benchmark_status(metric: str, value: float) -> str:
    """Return a status label relative to industry benchmarks."""
    benchmarks = {
        "auth_rate":       {"good": 95.0, "warn": 92.0},
        "decline_rate":    {"good": 5.0,  "warn": 8.0, "invert": True},
        "chargeback_rate": {"good": 0.5,  "warn": 1.0, "invert": True},
    }
    if metric not in benchmarks:
        return ""
    b = benchmarks[metric]
    invert = b.get("invert", False)
    if invert:
        if value <= b["good"]:
            return "GOOD"
        elif value <= b["warn"]:
            return "WARN"
        return "ALERT"
    else:
        if value >= b["good"]:
            return "GOOD"
        elif value >= b["warn"]:
            return "WARN"
        return "ALERT"
