"""Tests for metric calculation functions."""
import pytest
import pandas as pd

from src.metrics import (
    compute_auth_rate,
    compute_decline_rate,
    compute_chargeback_rate,
    add_moving_average,
    top_n_by,
    format_currency,
    format_percentage,
    benchmark_status,
)


def test_auth_rate_basic():
    df = pd.DataFrame({"status": ["approved", "approved", "approved", "declined"]})
    assert compute_auth_rate(df) == 75.0


def test_auth_rate_all_approved():
    df = pd.DataFrame({"status": ["approved"] * 100})
    assert compute_auth_rate(df) == 100.0


def test_auth_rate_none_approved():
    df = pd.DataFrame({"status": ["declined"] * 10})
    assert compute_auth_rate(df) == 0.0


def test_auth_rate_empty_df():
    assert compute_auth_rate(pd.DataFrame()) == 0.0


def test_auth_rate_missing_column():
    df = pd.DataFrame({"amount": [10, 20]})
    assert compute_auth_rate(df) == 0.0


def test_decline_rate_basic():
    df = pd.DataFrame({"status": ["approved"] * 19 + ["declined"]})
    assert compute_decline_rate(df) == 5.0


def test_chargeback_rate_basic():
    assert compute_chargeback_rate(1000, 3) == 0.3


def test_chargeback_rate_zero_approved():
    assert compute_chargeback_rate(0, 5) == 0.0


def test_add_moving_average():
    df = pd.DataFrame({"transactions": [10, 20, 30, 40, 50, 60, 70]})
    result = add_moving_average(df, "transactions", window=3)
    assert "transactions_ma3" in result.columns
    assert result["transactions_ma3"].iloc[-1] == 60.0


def test_add_moving_average_min_periods():
    df = pd.DataFrame({"transactions": [10, 20]})
    result = add_moving_average(df, "transactions", window=7)
    # min_periods=1, so first row should equal itself
    assert result["transactions_ma7"].iloc[0] == 10.0


def test_top_n_by():
    df = pd.DataFrame({"name": ["a", "b", "c", "d"], "volume": [100, 400, 200, 300]})
    result = top_n_by(df, "volume", n=2)
    assert len(result) == 2
    assert result.iloc[0]["name"] == "b"


def test_format_currency():
    assert format_currency(1234567.89) == "$1,234,567.89"
    assert format_currency(0.5) == "$0.50"


def test_format_percentage():
    assert format_percentage(95.123) == "95.12%"
    assert format_percentage(0.305, 3) == "0.305%"


def test_benchmark_status_auth_rate():
    assert benchmark_status("auth_rate", 97.0) == "GOOD"
    assert benchmark_status("auth_rate", 93.0) == "WARN"
    assert benchmark_status("auth_rate", 90.0) == "ALERT"


def test_benchmark_status_decline_rate():
    assert benchmark_status("decline_rate", 3.0) == "GOOD"
    assert benchmark_status("decline_rate", 6.0) == "WARN"
    assert benchmark_status("decline_rate", 9.0) == "ALERT"


def test_benchmark_status_chargeback_rate():
    assert benchmark_status("chargeback_rate", 0.3) == "GOOD"
    assert benchmark_status("chargeback_rate", 0.7) == "WARN"
    assert benchmark_status("chargeback_rate", 1.5) == "ALERT"


def test_benchmark_status_unknown_metric():
    assert benchmark_status("unknown_metric", 50.0) == ""
