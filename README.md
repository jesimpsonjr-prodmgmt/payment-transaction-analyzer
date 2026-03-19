# Payment Transaction Analyzer

A Python CLI tool for analyzing payment transaction data and generating key performance metrics used in the payments industry.

## What It Does

Connects to a transaction database (SQLite or PostgreSQL), runs analytical queries, and generates reports including:

- **Authorization rates** by card type, entry mode, and merchant category
- **Decline analysis** with top decline codes and industry benchmark comparisons
- **Chargeback metrics** including rates, win rates, and reason code breakdown
- **Volume analysis** by merchant, time period, and payment method
- **Trend charts** — daily volume and 7-day moving average

## Why I Built This

After 20+ years in fintech and payments, I wanted to demonstrate how product managers and analysts evaluate payment system health. These are the same metrics I tracked while managing products that processed millions of transactions.

The authorization rate, decline code distribution, and chargeback rate are the core KPIs every payments PM watches daily. This tool makes it easy to explore them against realistic synthetic data.

## Installation

```bash
git clone https://github.com/jesimpsonjr-prodmgmt/payment-transaction-analyzer.git
cd payment-transaction-analyzer
pip install -r requirements.txt
```

## Quick Start

```bash
# Seed the database with 10,000 realistic sample transactions
python -m src.cli init --db sqlite --records 10000

# Run analysis for last 30 days
python -m src.cli analyze --period 30d

# Export to CSV
python -m src.cli analyze --period 90d --output csv --file output/report.csv

# Generate charts (PNG)
python -m src.cli analyze --period 30d --charts

# Filter by merchant category code
python -m src.cli analyze --mcc 5411 --period 30d

# Filter by merchant name (partial match)
python -m src.cli analyze --merchant "Amazon" --period 30d
```

## Using PostgreSQL

```bash
# Set connection string in .env
DATABASE_URL=postgresql://user:pass@localhost:5432/payments

python -m src.cli init --db postgres --records 10000
python -m src.cli analyze --db postgres --period 30d
```

## Metrics Explained

| Metric | Description | Industry Benchmark |
|--------|-------------|-------------------|
| Authorization Rate | Approved / Total Attempts | 95–98% |
| Decline Rate | Declined / Total Attempts | 2–5% |
| Chargeback Rate | Chargebacks / Approved | < 0.5% |

Each metric is labeled `[GOOD]`, `[WARN]`, or `[ALERT]` relative to industry benchmarks.

## Sample Output

```
═══════════════════════════════════════════════════════════════════
             PAYMENT TRANSACTION ANALYSIS
                  Last 30 Days
═══════════════════════════════════════════════════════════════════

SUMMARY
───────────────────────────────────────────────────────────────────
Total Transactions:            9,412
Total Volume:               $1,143,221.50
Avg Transaction:                  $121.47
Authorization Rate:                94.3%  [WARN]
Decline Rate:                       5.7%  [WARN]
Chargeback Rate:                   0.29%  [GOOD]
```

## Data Model

```
transactions   — core transaction records (merchant, amount, card type, status)
chargebacks    — linked chargeback disputes with reason codes and outcomes
mcc_codes      — Merchant Category Code reference table
```

## Running Tests

```bash
pytest tests/ -v
```

## Tech Stack

- Python 3.10+
- SQLite (default) / PostgreSQL
- pandas, tabulate, matplotlib
- click, rich, python-dotenv

## License

MIT
