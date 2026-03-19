"""Generate realistic sample payment transaction data for demos."""
from __future__ import annotations

import random
import uuid
from datetime import datetime, timedelta

from src.database import DBConnection

# --- Reference data ---

MCC_CODES = [
    ("5411", "Grocery Stores, Supermarkets",      "retail"),
    ("5812", "Eating Places, Restaurants",         "restaurant"),
    ("5912", "Drug Stores and Pharmacies",         "retail"),
    ("5999", "Miscellaneous Retail",               "retail"),
    ("4111", "Transportation - Suburban/Local",    "travel"),
    ("4121", "Taxicabs/Limousines",                "travel"),
    ("4816", "Computer Network/Information Services", "services"),
    ("5734", "Computer and Computer Software",     "retail"),
    ("7011", "Hotels and Motels",                  "travel"),
    ("7941", "Athletic Clubs/Parks",               "services"),
    ("5651", "Family Clothing Stores",             "retail"),
    ("5691", "Men's and Women's Clothing",         "retail"),
    ("5311", "Department Stores",                  "retail"),
    ("5541", "Service Stations",                   "retail"),
    ("5045", "Computers, Peripherals, Software",   "services"),
]

MERCHANTS = [
    ("M001", "Whole Foods Market",    "5411"),
    ("M002", "Amazon",                "5999"),
    ("M003", "Walgreens",             "5912"),
    ("M004", "Uber",                  "4121"),
    ("M005", "Delta Airlines",        "4111"),
    ("M006", "Marriott Hotels",       "7011"),
    ("M007", "Apple Store",           "5734"),
    ("M008", "Best Buy",              "5734"),
    ("M009", "Target",                "5311"),
    ("M010", "Shell Gas Station",     "5541"),
    ("M011", "Netflix",               "4816"),
    ("M012", "Spotify",               "4816"),
    ("M013", "Nike",                  "5651"),
    ("M014", "Starbucks",             "5812"),
    ("M015", "Chipotle",              "5812"),
    ("M016", "H&M",                   "5691"),
    ("M017", "Costco",                "5311"),
    ("M018", "Lyft",                  "4121"),
    ("M019", "Planet Fitness",        "7941"),
    ("M020", "Microsoft",             "5045"),
]

CARD_TYPES = [
    ("visa",       0.50),
    ("mastercard", 0.33),
    ("amex",       0.12),
    ("discover",   0.05),
]

ENTRY_MODES = [
    ("chip",        0.43),
    ("contactless", 0.25),
    ("ecommerce",   0.20),
    ("swipe",       0.08),
    ("keyed",       0.04),
]

# Auth rates by entry mode — realistic industry figures
ENTRY_MODE_AUTH_RATES = {
    "chip":        0.963,
    "contactless": 0.958,
    "ecommerce":   0.913,
    "swipe":       0.897,
    "keyed":       0.842,
}

DECLINE_CODES = [
    ("insufficient_funds",  0.39),
    ("do_not_honor",        0.26),
    ("expired_card",        0.15),
    ("invalid_cvv",         0.12),
    ("lost_stolen",         0.05),
    ("other",               0.03),
]

CHARGEBACK_REASON_CODES = [
    ("4837", "No Cardholder Authorization",       0.375),
    ("4863", "Cardholder Does Not Recognize",     0.250),
    ("4853", "Defective/Not as Described",        0.187),
    ("4855", "Goods or Services Not Provided",    0.125),
    ("4834", "Duplicate Processing",              0.063),
]

PROCESSORS = ["Stripe", "Adyen", "Braintree", "Square", "Worldpay"]


def _weighted_choice(options: list[tuple]) -> str:
    items  = [o[0] for o in options]
    weights = [o[-1] for o in options]
    return random.choices(items, weights=weights, k=1)[0]


def generate(db: DBConnection, num_records: int = 10_000, days_back: int = 90) -> None:
    """Seed the database with realistic transaction and chargeback data."""
    _seed_mcc_codes(db)
    tx_ids = _seed_transactions(db, num_records, days_back)
    _seed_chargebacks(db, tx_ids)


def _seed_mcc_codes(db: DBConnection) -> None:
    db.executemany(
        "INSERT OR IGNORE INTO mcc_codes (mcc_code, description, category) VALUES (?, ?, ?)",
        MCC_CODES,
    )


def _seed_transactions(db: DBConnection, num_records: int, days_back: int) -> list[str]:
    now = datetime.utcnow()
    rows = []
    approved_ids = []

    for _ in range(num_records):
        merchant_id, merchant_name, mcc = random.choice(MERCHANTS)
        card_type  = _weighted_choice(CARD_TYPES)
        entry_mode = _weighted_choice(ENTRY_MODES)
        tx_type    = random.choices(["sale", "refund", "void"], weights=[0.93, 0.05, 0.02])[0]
        amount     = round(random.lognormvariate(4.2, 0.9), 2)  # realistic log-normal distribution
        amount     = max(1.0, min(amount, 5000.0))
        created_at = now - timedelta(
            days=random.uniform(0, days_back),
            hours=random.uniform(0, 24),
        )

        auth_threshold = ENTRY_MODE_AUTH_RATES.get(entry_mode, 0.95)
        if random.random() < auth_threshold:
            status       = "approved"
            decline_code = None
        else:
            status       = "declined"
            decline_code = _weighted_choice(DECLINE_CODES)

        tx_id = str(uuid.uuid4())
        if status == "approved" and tx_type == "sale":
            approved_ids.append((tx_id, amount))

        rows.append((
            tx_id, merchant_id, merchant_name, mcc,
            amount, "USD", card_type, entry_mode, tx_type,
            status, decline_code, random.choice(PROCESSORS),
            created_at.strftime("%Y-%m-%d %H:%M:%S"),
        ))

    db.executemany(
        """INSERT OR IGNORE INTO transactions
           (transaction_id, merchant_id, merchant_name, mcc_code, amount,
            currency, card_type, entry_mode, transaction_type, status,
            decline_code, processor, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        rows,
    )
    return approved_ids


def _seed_chargebacks(db: DBConnection, approved_ids: list[tuple]) -> None:
    """Seed ~0.3% of approved transactions as chargebacks."""
    chargeback_rate = 0.003
    candidates = random.sample(approved_ids, int(len(approved_ids) * chargeback_rate))
    now = datetime.utcnow()
    rows = []
    for tx_id, amount in candidates:
        code, desc, _ = random.choices(
            CHARGEBACK_REASON_CODES,
            weights=[r[2] for r in CHARGEBACK_REASON_CODES],
        )[0]
        cb_status = random.choices(["won", "lost", "open", "pending"], weights=[0.45, 0.30, 0.15, 0.10])[0]
        created_at = now - timedelta(days=random.uniform(0, 60))
        rows.append((
            str(uuid.uuid4()), tx_id, code, desc,
            round(amount, 2), cb_status,
            created_at.strftime("%Y-%m-%d %H:%M:%S"),
        ))

    db.executemany(
        """INSERT OR IGNORE INTO chargebacks
           (chargeback_id, transaction_id, reason_code, reason_description,
            amount, status, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        rows,
    )
