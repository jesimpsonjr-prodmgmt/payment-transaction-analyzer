"""Report generation — terminal, CSV, and chart output."""
from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path

import pandas as pd
from tabulate import tabulate

from src.database import DBConnection
from src import queries
from src.metrics import (
    add_moving_average,
    format_currency,
    format_percentage,
    benchmark_status,
)

_SEP  = "═" * 67
_DASH = "─" * 67


def _hdr(title: str) -> str:
    return f"\n{title}\n{_DASH}"


def generate_terminal_report(
    db: DBConnection,
    period: str = "30d",
    mcc_code: str = None,
    merchant: str = None,
) -> str:
    """Build and return the full analysis report as a string."""
    lines = []
    lines.append(_SEP)
    lines.append("             PAYMENT TRANSACTION ANALYSIS")
    lines.append(f"                  Last {period.rstrip('d')} Days")
    lines.append(_SEP)

    # --- Summary ---
    summary = queries.summary_stats(db, period, mcc_code, merchant)
    if summary.empty or summary["total_transactions"].iloc[0] is None:
        lines.append("\nNo transactions found for the specified period/filter.")
        return "\n".join(lines)

    row = summary.iloc[0]
    auth_status = benchmark_status("auth_rate", row["auth_rate"])
    dcl_status  = benchmark_status("decline_rate", row["decline_rate"])

    cb = queries.chargeback_summary(db, period)
    cb_rate = cb.iloc[0]["chargeback_rate"] if not cb.empty else 0.0
    cb_status = benchmark_status("chargeback_rate", cb_rate or 0.0)

    lines.append(_hdr("SUMMARY"))
    lines.append(f"{'Total Transactions:':<28}{int(row['total_transactions']):>12,}")
    lines.append(f"{'Total Volume:':<28}{format_currency(row['total_volume']):>12}")
    lines.append(f"{'Avg Transaction:':<28}{format_currency(row['avg_transaction']):>12}")
    lines.append(f"{'Authorization Rate:':<28}{format_percentage(row['auth_rate']):>12}  [{auth_status}]")
    lines.append(f"{'Decline Rate:':<28}{format_percentage(row['decline_rate']):>12}  [{dcl_status}]")
    lines.append(f"{'Chargeback Rate:':<28}{format_percentage(cb_rate or 0.0, 3):>12}  [{cb_status}]")

    # --- Auth by card type ---
    card_df = queries.auth_by_card_type(db, period)
    if not card_df.empty:
        lines.append(_hdr("AUTHORIZATION BY CARD TYPE"))
        display = card_df.copy()
        display["total_volume"] = display["total_volume"].apply(format_currency)
        display["auth_rate"]    = display["auth_rate"].apply(format_percentage)
        display.columns = ["Card Type", "Transactions", "Volume", "Auth Rate"]
        lines.append(tabulate(display, headers="keys", tablefmt="simple", showindex=False))

    # --- Auth by entry mode ---
    entry_df = queries.auth_by_entry_mode(db, period)
    if not entry_df.empty:
        lines.append(_hdr("AUTHORIZATION BY ENTRY MODE"))
        display = entry_df.copy()
        display["auth_rate"] = display["auth_rate"].apply(format_percentage)
        display.columns = ["Entry Mode", "Transactions", "Auth Rate"]
        lines.append(tabulate(display, headers="keys", tablefmt="simple", showindex=False))

    # --- Top decline codes ---
    decline_df = queries.top_decline_codes(db, period)
    if not decline_df.empty:
        lines.append(_hdr("TOP DECLINE CODES"))
        display = decline_df.copy()
        display["percentage"] = display["percentage"].apply(format_percentage)
        display["decline_code"] = display["decline_code"].str.replace("_", " ").str.title()
        display.columns = ["Decline Code", "Count", "Percentage"]
        lines.append(tabulate(display, headers="keys", tablefmt="simple", showindex=False))

    # --- Chargeback summary ---
    if not cb.empty:
        cb_row = cb.iloc[0]
        lines.append(_hdr("CHARGEBACK SUMMARY"))
        lines.append(f"{'Total Chargebacks:':<28}{int(cb_row['total_chargebacks'] or 0):>12,}")
        lines.append(f"{'Chargeback Rate:':<28}{format_percentage(cb_rate or 0.0, 3):>12}")
        win = cb_row["win_rate"]
        lines.append(f"{'Win Rate:':<28}{format_percentage(win or 0.0):>12}")

        reason_df = queries.chargeback_by_reason(db, period)
        if not reason_df.empty:
            lines.append("\nTop Reason Codes:")
            for _, r in reason_df.iterrows():
                lines.append(f"  {r['reason_code']} - {r['reason_description']:<40} {int(r['count'])} ({r['percentage']}%)")

    # --- Top merchants ---
    merch_df = queries.top_merchants(db, period)
    if not merch_df.empty:
        lines.append(_hdr("TOP MERCHANTS BY VOLUME"))
        display = merch_df.copy()
        display["volume"]     = display["volume"].apply(format_currency)
        display["avg_ticket"] = display["avg_ticket"].apply(format_currency)
        display.columns = ["Merchant", "Transactions", "Volume", "Avg Ticket"]
        lines.append(tabulate(display, headers="keys", tablefmt="simple", showindex=False))

    lines.append(f"\n{_SEP}")
    lines.append(f"Report generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(_SEP)

    return "\n".join(lines)


def export_csv(db: DBConnection, period: str = "30d", output_path: str = "output/report.csv") -> Path:
    """Export key metrics to a CSV file."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, "w", newline="") as f:
        writer = csv.writer(f)

        writer.writerow(["=== SUMMARY ==="])
        summary = queries.summary_stats(db, period)
        if not summary.empty:
            writer.writerow(summary.columns.tolist())
            writer.writerow(summary.iloc[0].tolist())

        writer.writerow([])
        writer.writerow(["=== AUTH BY CARD TYPE ==="])
        card_df = queries.auth_by_card_type(db, period)
        if not card_df.empty:
            writer.writerow(card_df.columns.tolist())
            writer.writerows(card_df.values.tolist())

        writer.writerow([])
        writer.writerow(["=== TOP DECLINE CODES ==="])
        decline_df = queries.top_decline_codes(db, period)
        if not decline_df.empty:
            writer.writerow(decline_df.columns.tolist())
            writer.writerows(decline_df.values.tolist())

        writer.writerow([])
        writer.writerow(["=== DAILY TREND ==="])
        trend_df = queries.daily_trend(db, period)
        if not trend_df.empty:
            writer.writerow(trend_df.columns.tolist())
            writer.writerows(trend_df.values.tolist())

    return path


def generate_charts(db: DBConnection, period: str = "30d", output_dir: str = "output") -> list[Path]:
    """Generate charts and save as PNG files. Returns list of saved paths."""
    try:
        import matplotlib.pyplot as plt
        import matplotlib.dates as mdates
    except ImportError:
        raise SystemExit("matplotlib is required for charts. Run: pip install matplotlib")

    Path(output_dir).mkdir(parents=True, exist_ok=True)
    saved = []

    # 1. Auth rate by card type (horizontal bar)
    card_df = queries.auth_by_card_type(db, period)
    if not card_df.empty:
        fig, ax = plt.subplots(figsize=(8, 4))
        colors = ["#3b82f6" if r >= 95 else "#f59e0b" if r >= 92 else "#ef4444"
                  for r in card_df["auth_rate"]]
        ax.barh(card_df["card_type"], card_df["auth_rate"], color=colors)
        ax.set_xlabel("Authorization Rate (%)")
        ax.set_title(f"Auth Rate by Card Type — Last {period.rstrip('d')} Days")
        ax.axvline(95, color="#6b7280", linestyle="--", linewidth=0.8, label="95% benchmark")
        ax.legend()
        ax.set_xlim(80, 100)
        for i, v in enumerate(card_df["auth_rate"]):
            ax.text(v + 0.1, i, f"{v}%", va="center", fontsize=9)
        plt.tight_layout()
        p = Path(output_dir) / f"auth_by_card_type_{period}.png"
        plt.savefig(p, dpi=150)
        plt.close()
        saved.append(p)

    # 2. Daily volume trend with 7-day MA
    trend_df = queries.daily_trend(db, period)
    if not trend_df.empty:
        trend_df = add_moving_average(trend_df, "transactions")
        trend_df["date"] = pd.to_datetime(trend_df["date"])
        fig, ax = plt.subplots(figsize=(10, 4))
        ax.bar(trend_df["date"], trend_df["transactions"], color="#93c5fd", label="Daily")
        ax.plot(trend_df["date"], trend_df["transactions_ma7"], color="#1d4ed8",
                linewidth=2, label="7-day MA")
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%m/%d"))
        ax.xaxis.set_major_locator(mdates.WeekdayLocator(interval=1))
        plt.xticks(rotation=45)
        ax.set_ylabel("Transactions")
        ax.set_title(f"Daily Transaction Volume — Last {period.rstrip('d')} Days")
        ax.legend()
        plt.tight_layout()
        p = Path(output_dir) / f"daily_volume_{period}.png"
        plt.savefig(p, dpi=150)
        plt.close()
        saved.append(p)

    # 3. Decline code distribution (pie chart)
    decline_df = queries.top_decline_codes(db, period)
    if not decline_df.empty:
        fig, ax = plt.subplots(figsize=(7, 7))
        labels = decline_df["decline_code"].str.replace("_", " ").str.title()
        ax.pie(decline_df["decline_count"], labels=labels, autopct="%1.1f%%", startangle=90)
        ax.set_title(f"Decline Code Distribution — Last {period.rstrip('d')} Days")
        plt.tight_layout()
        p = Path(output_dir) / f"decline_codes_{period}.png"
        plt.savefig(p, dpi=150)
        plt.close()
        saved.append(p)

    return saved
