import re
from collections import defaultdict
from datetime import datetime, timedelta
from statistics import median

STORE_CODE_RE = re.compile(r"(?:\*+\d+|STORE\s*#\d+)$")
DIGIT_RE = re.compile(r"\b\d+\b")
NON_ALPHA_RE = re.compile(r"[^A-Z\s]")
MULTI_SPACE_RE = re.compile(r"\s+")

SPECIAL_NORMALIZERS = [
    ("GOOGLE EPIC GAMES", "EPIC GAMES"),
    ("GOOGLE PLAY EPIC", "EPIC GAMES"),
    ("APPLE.COM/BILL", "APPLE.COM"),
    ("MICROSOFT XBOXLIVE", "MICROSOFT"),
    ("MICROSOFT SERVICE", "MICROSOFT"),
    ("PLAYSTATION NETWORK", "PLAYSTATION"),
]


def _parse_date(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        try:
            return datetime.strptime(value[:10], "%Y-%m-%d")
        except ValueError:
            return None


def normalize_vendor(description: str) -> str:
    text = (description or "").upper()
    if not text.strip():
        return ""
    text = STORE_CODE_RE.sub("", text)
    text = text.replace("/", " ")
    text = DIGIT_RE.sub("", text)
    text = NON_ALPHA_RE.sub(" ", text)
    text = MULTI_SPACE_RE.sub(" ", text).strip()
    for pattern, replacement in SPECIAL_NORMALIZERS:
        if pattern in text:
            return replacement
    return text


def detect_bills(transactions):
    vendor_map = defaultdict(list)
    for tx in transactions:
        amount = tx.get("amount") or 0.0
        if amount >= 0:
            continue
        vendor = normalize_vendor(tx.get("description"))
        if not vendor:
            vendor = normalize_vendor(tx.get("category"))
        category = (tx.get("category") or "Uncategorized").strip()
        record = {
            "id": tx.get("id"),
            "date": tx.get("date"),
            "amount": amount,
            "category": category,
        }
        vendor_map[vendor].append(record)

    bills = []
    for vendor, records in vendor_map.items():
        if not vendor or len(records) < 2:
            continue
        records = sorted(records, key=lambda row: row.get("date") or "")
        dates = [_parse_date(row.get("date")) for row in records]
        dates = [dt for dt in dates if dt]
        if not dates:
            continue
        intervals = [
            (dates[i] - dates[i - 1]).days for i in range(1, len(dates))
        ] if len(dates) > 1 else []
        likely_interval = int(median(intervals)) if intervals else 30
        likely_next = (
            (dates[-1] + timedelta(days=likely_interval)).date().isoformat()
            if dates
            else ""
        )
        amounts = [row["amount"] for row in records]
        median_amount = median(amounts)
        amount_range = (min(amounts), max(amounts))
        category_values = [
            row["category"].upper() for row in records if row.get("category")
        ]
        category = (
            max(set(category_values), key=category_values.count)
            if category_values
            else "Uncategorized"
        )
        trend_color = "green"
        if len(amounts) >= 2 and amounts[-1] < amounts[-2]:
            trend_color = "red"
        bills.append(
            {
                "vendor": vendor,
                "category": category.title(),
                "median_amount": median_amount,
                "amount_range": amount_range,
                "frequency": len(records),
                "first_seen": dates[0].date().isoformat(),
                "last_seen": dates[-1].date().isoformat(),
                "interval_days": intervals,
                "likely_next": likely_next,
                "transactions": [
                    {"id": row["id"], "date": row["date"], "amount": row["amount"]}
                    for row in records
                ],
                "trend_color": trend_color,
            }
        )
    bills.sort(key=lambda entry: (-entry["frequency"], entry["vendor"]))
    return bills
