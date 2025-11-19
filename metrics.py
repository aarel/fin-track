import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from statistics import mean, stdev

from transaction_type import classify_transaction

from recurring_patterns import normalize_vendor
from bills_detector import detect_bills

DATA_DIR = Path("data")
TRANSACTIONS_PATH = DATA_DIR / "transactions.json"
METRICS_PATH = DATA_DIR / "metrics.json"


def _ensure_data_dir():
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def save_transactions_json(transactions):
    _ensure_data_dir()
    with TRANSACTIONS_PATH.open("w", encoding="utf-8") as fh:
        json.dump(transactions, fh, default=str, indent=2)


def load_transactions_from_json():
    if not TRANSACTIONS_PATH.exists():
        return []
    with TRANSACTIONS_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def save_metrics_json(metrics_data):
    _ensure_data_dir()
    with METRICS_PATH.open("w", encoding="utf-8") as fh:
        json.dump(metrics_data, fh, default=str, indent=2)


def _as_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _extract_month(value):
    if not value:
        return None
    return value[:7]


def _extract_date(value):
    if not value:
        return None
    return value[:10]


def compute_category_breakdown(transactions):
    totals = defaultdict(float)
    for tx in transactions:
        totals[tx["category"]] += _as_float(tx["amount"])
    total_outflows = sum(
        abs(_as_float(tx["amount"])) for tx in transactions if _as_float(tx["amount"]) < 0
    )
    percents = {}
    for category, total in totals.items():
        if total_outflows:
            percents[category] = abs(total) / total_outflows
        else:
            percents[category] = 0.0
    return dict(totals), percents


def compute_monthly(transactions):
    monthly = defaultdict(float)
    for tx in transactions:
        month_key = _extract_month(tx["date"])
        if not month_key:
            continue
        monthly[month_key] += _as_float(tx["amount"])
    sorted_months = sorted(monthly.items())
    mom_change = {}
    previous_total = None
    for month, total in sorted_months:
        if previous_total is not None:
            mom_change[month] = total - previous_total
        previous_total = total
    return dict(sorted_months), mom_change


def compute_recurring(transactions):
    grouped = defaultdict(list)
    for tx in transactions:
        vendor = normalize_vendor(tx.get("description"))
        if not vendor:
            continue
        grouped[vendor].append(tx)

    recurring = []
    for vendor, rows in grouped.items():
        if len(rows) < 3:
            continue
        amounts = [_as_float(row["amount"]) for row in rows]
        avg_amount = mean(amounts)
        if abs(avg_amount) < 1e-9:
            continue
        std_dev = stdev(amounts) if len(amounts) > 1 else 0.0
        rel_variance = std_dev / abs(avg_amount)
        if rel_variance > 0.1:
            continue
        last_seen = max(_extract_date(row["date"]) or "" for row in rows)
        try:
            last_seen_dt = datetime.fromisoformat(last_seen) if last_seen else datetime.min
        except ValueError:
            last_seen_dt = datetime.min
        recurring.append(
            {
                "vendor": vendor.title(),
                "frequency": len(rows),
                "amount": avg_amount,
                "last_seen": last_seen,
                "last_seen_dt": last_seen_dt,
            }
        )

    recurring.sort(
        key=lambda entry: (
            -entry["frequency"],
            -entry["last_seen_dt"].timestamp(),
            -entry["amount"],
        )
    )
    return recurring


def compute_category_month_matrix(transactions):
    matrix = defaultdict(lambda: defaultdict(float))
    for tx in transactions:
        month = _extract_month(tx["date"])
        if not month:
            continue
        matrix[tx["category"]][month] += _as_float(tx["amount"])
    return {category: dict(months) for category, months in matrix.items()}


def compute_category_totals(transactions):
    totals = defaultdict(float)
    for tx in transactions:
        totals[tx["category"]] += _as_float(tx["amount"])
    return dict(totals)


def compute_metrics(transactions):
    cleaned = []
    for tx in transactions:
        amount = _as_float(tx.get("amount"))
        description = tx.get("description")
        category = tx.get("category") or "Uncategorized"
        transaction_type = tx.get("transaction_type") or classify_transaction(
            description, category, amount
        )
        cleaned.append(
            {
                "id": tx.get("id"),
                "date": tx.get("date"),
                "description": description,
                "amount": amount,
                "category": category,
                "transaction_type": transaction_type,
            }
        )
    inflows = sum(tx["amount"] for tx in cleaned if tx["amount"] > 0)
    outflows = sum(tx["amount"] for tx in cleaned if tx["amount"] < 0)
    net = inflows + outflows
    days = {d for d in (_extract_date(tx["date"]) for tx in cleaned) if d}
    average_daily_spend = abs(outflows) / len(days) if days else 0.0
    category_totals, category_percent = compute_category_breakdown(cleaned)
    categories = {
        name: {"total": total, "percent": category_percent.get(name, 0.0)}
        for name, total in category_totals.items()
    }
    inflow_categories = {name: payload for name, payload in categories.items() if payload["total"] >= 0}
    outflow_categories = {name: payload for name, payload in categories.items() if payload["total"] < 0}
    monthly_totals, mom_change = compute_monthly(cleaned)
    top_expenses_candidates = sorted(
        (tx for tx in cleaned if tx["amount"] < 0),
        key=lambda tx: abs(tx["amount"]),
        reverse=True,
    )
    unique_keys = set()
    top_expenses_tx = []
    for tx in top_expenses_candidates:
        key = (
            normalize_vendor(tx["description"]),
            tx["amount"],
        )
        if key in unique_keys:
            continue
        unique_keys.add(key)
        top_expenses_tx.append(tx)
        if len(top_expenses_tx) >= 10:
            break
    top_expenses = [
        {
            "date": tx["date"],
            "description": tx["description"],
            "category": tx["category"],
            "amount": tx["amount"],
        }
        for tx in top_expenses_tx
    ]
    recurring = compute_recurring(cleaned)
    detected_bills = detect_bills(cleaned)
    return {
        "inflows": inflows,
        "outflows": outflows,
        "net": net,
        "average_daily_spend": average_daily_spend,
        "categories": categories,
        "inflow_categories": inflow_categories,
        "outflow_categories": outflow_categories,
        "category_totals": category_totals,
        "monthly": monthly_totals,
        "mom_change": mom_change,
        "top_expenses": top_expenses,
        "recurring": recurring,
        "bills": detected_bills,
    }
