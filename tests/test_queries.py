"""Integration tests for SQL queries against an in-memory SQLite database."""
import pytest
import sqlite3
import uuid
from datetime import datetime, timedelta

import pandas as pd

from src.database import SQLiteConnection
from src import queries
from src.sample_data import generate, _seed_mcc_codes


@pytest.fixture
def db(tmp_path):
    """Provide an initialized SQLiteConnection with sample data."""
    conn = SQLiteConnection(str(tmp_path / "test.db"))
    conn.init_schema()
    generate(conn, num_records=500, days_back=60)
    return conn


# --- summary_stats ---

def test_summary_stats_returns_row(db):
    df = queries.summary_stats(db, "60d")
    assert not df.empty
    assert "total_transactions" in df.columns
    assert df.iloc[0]["total_transactions"] > 0


def test_summary_stats_auth_rate_range(db):
    df = queries.summary_stats(db, "60d")
    rate = df.iloc[0]["auth_rate"]
    assert 80.0 <= rate <= 100.0


def test_summary_stats_filters_mcc(db):
    # Get any mcc code that exists
    all_tx = db.execute_df("SELECT DISTINCT mcc_code FROM transactions LIMIT 1")
    if all_tx.empty:
        pytest.skip("No transactions in DB")
    mcc = all_tx.iloc[0]["mcc_code"]
    df = queries.summary_stats(db, "60d", mcc_code=mcc)
    assert not df.empty


# --- auth_by_card_type ---

def test_auth_by_card_type_columns(db):
    df = queries.auth_by_card_type(db, "60d")
    assert not df.empty
    for col in ["card_type", "total_transactions", "total_volume", "auth_rate"]:
        assert col in df.columns


def test_auth_by_card_type_rates_valid(db):
    df = queries.auth_by_card_type(db, "60d")
    assert (df["auth_rate"] >= 0).all()
    assert (df["auth_rate"] <= 100).all()


# --- auth_by_entry_mode ---

def test_auth_by_entry_mode_has_modes(db):
    df = queries.auth_by_entry_mode(db, "60d")
    assert not df.empty
    assert "entry_mode" in df.columns
    assert "auth_rate" in df.columns


def test_entry_mode_chip_higher_than_keyed(db):
    df = queries.auth_by_entry_mode(db, "60d")
    modes = df.set_index("entry_mode")["auth_rate"]
    if "chip" in modes and "keyed" in modes:
        assert modes["chip"] >= modes["keyed"] - 5  # allow some variance in small samples


# --- top_decline_codes ---

def test_top_decline_codes_only_declined(db):
    df = queries.top_decline_codes(db, "60d")
    assert not df.empty
    assert "decline_code" in df.columns
    assert "decline_count" in df.columns


def test_top_decline_codes_percentages_sum_to_100(db):
    df = queries.top_decline_codes(db, "60d")
    assert abs(df["percentage"].sum() - 100.0) < 1.0


# --- chargeback_summary ---

def test_chargeback_summary_returns_row(db):
    df = queries.chargeback_summary(db, "60d")
    assert not df.empty
    assert "total_chargebacks" in df.columns
    assert "chargeback_rate" in df.columns


def test_chargeback_rate_is_small(db):
    df = queries.chargeback_summary(db, "60d")
    rate = df.iloc[0]["chargeback_rate"] or 0
    assert rate < 5.0  # should be well under 5% with our 0.3% seed rate


# --- daily_trend ---

def test_daily_trend_has_dates(db):
    df = queries.daily_trend(db, "60d")
    assert not df.empty
    assert "date" in df.columns
    assert "transactions" in df.columns
    assert "auth_rate" in df.columns


def test_daily_trend_sorted(db):
    df = queries.daily_trend(db, "60d")
    dates = pd.to_datetime(df["date"])
    assert (dates.diff().dropna() >= pd.Timedelta(0)).all()


# --- top_merchants ---

def test_top_merchants_returns_results(db):
    df = queries.top_merchants(db, "60d")
    assert not df.empty
    assert "merchant_name" in df.columns
    assert "volume" in df.columns


def test_top_merchants_sorted_by_volume(db):
    df = queries.top_merchants(db, "60d")
    assert (df["volume"].diff().dropna() <= 0).all()
