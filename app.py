import csv
from datetime import datetime, date

from flask import Flask, render_template, request, redirect, url_for
from pathlib import Path
from typing import Optional

from db import close_db, get_db, init_db, log_import_event
from metrics import (
    compute_category_month_matrix,
    compute_metrics,
    compute_recurring,
    load_transactions_from_json,
    save_metrics_json,
    save_transactions_json,
)
from visualizations_altair import (
    category_chart_altair,
    cashflow_over_time_altair,
    category_share_altair,
    category_trends_altair,
    anomaly_detection_altair,
    income_vs_expense_altair,
    monthly_cashflow_altair,
    expense_trend_altair,
    spending_heatmap_altair,
    cumulative_balance_altair,
    bill_sparkline_json,
)
from transaction_type import classify_transaction
from bills_detector import detect_bills


PER_PAGE = 50
REQUIRED_COLUMNS = ("date", "description", "amount", "category")

app = Flask(__name__, instance_relative_config=True)
app.config["DATABASE"] = app.instance_path + "/fin_track.db"
Path(app.instance_path).mkdir(parents=True, exist_ok=True)


def current_timestamp():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def _normalize_category_label(value: Optional[str]) -> str:
    return (value or "Uncategorized").strip()


def load_transactions(
    page: Optional[int] = None,
    filter_categories=None,
    sort_by=None,
    type_filter=None,
    search_term=None,
    paginate=True,
):
    if page is None:
        return load_transactions_from_json()

    db = get_db()
    where_clauses = []
    params = []
    if filter_categories:
        placeholders = ", ".join("?" for _ in filter_categories)
        where_clauses.append(f"category IN ({placeholders})")
        params.extend(filter_categories)

    if type_filter in {"income", "expense"}:
        where_clauses.append("transaction_type = ?")
        params.append(type_filter)

    cleaned_search = (search_term or "").strip()
    if cleaned_search:
        wildcard = f"%{cleaned_search}%"
        where_clauses.append("(description LIKE ? OR category LIKE ?)")
        params.extend([wildcard, wildcard])

    where_clause = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

    summary_row = db.execute(
        f"""
        SELECT
            COUNT(1) AS count,
            COALESCE(SUM(amount), 0) AS total_amount,
            COALESCE(SUM(CASE WHEN amount >= 0 THEN amount ELSE 0 END), 0) AS total_credits,
            COALESCE(SUM(CASE WHEN amount < 0 THEN -amount ELSE 0 END), 0) AS total_debits
        FROM transactions
        {where_clause}
        """,
        params,
    ).fetchone()
    total_count = summary_row["count"] if summary_row["count"] is not None else 0
    if paginate:
        total_pages = max(1, (total_count + PER_PAGE - 1) // PER_PAGE)
        sanitized_page = max(1, min(page, total_pages))
        offset = (sanitized_page - 1) * PER_PAGE
    else:
        total_pages = 1
        sanitized_page = 1
        offset = 0

    order_clause = "ORDER BY date DESC, id DESC"
    if sort_by == "most_expensive":
        order_clause = "ORDER BY amount ASC"
    elif sort_by == "least_expensive":
        order_clause = "ORDER BY amount DESC"
    elif sort_by == "oldest":
        order_clause = "ORDER BY date ASC, id ASC"
    elif sort_by == "newest":
        order_clause = "ORDER BY date DESC, id DESC"

    query = f"""
        SELECT id, date, description, amount, category, transaction_type
        FROM transactions
        {where_clause}
        {order_clause}
    """
    if paginate:
        query += "\n        LIMIT ? OFFSET ?"
        query_params = (*params, PER_PAGE, offset)
    else:
        query_params = params
    transactions = db.execute(query, query_params).fetchall()

    start_index = offset + 1 if total_count else 0
    end_index = offset + len(transactions)
    summary = {
        "total_amount": summary_row["total_amount"] or 0,
        "total_credits": summary_row["total_credits"] or 0,
        "total_debits": summary_row["total_debits"] or 0,
    }
    date_row = db.execute(
        f"""
        SELECT
            MIN(date) AS start_date,
            MAX(date) AS end_date
        FROM transactions
        {where_clause}
        """,
        params,
    ).fetchone()

    summary_dates = {
        "start": date_row["start_date"] if date_row else None,
        "end": date_row["end_date"] if date_row else None,
    }

    return (
        transactions,
        summary,
        sanitized_page,
        total_pages,
        total_count,
        start_index,
        end_index,
        summary_dates,
    )


def _normalize_header(name: str) -> str:
    return (name or "").strip().lower()


def parse_csv_rows(file_storage):
    text = file_storage.stream.read().decode("utf-8-sig")
    lines = text.splitlines()
    if not lines:
        raise ValueError("Uploaded CSV is empty.")

    reader = csv.DictReader(lines)
    if not reader.fieldnames:
        raise ValueError("CSV must include a header row.")

    normalized_headers = {
        header: _normalize_header(header) for header in reader.fieldnames
    }

    header_map = {}
    for column in REQUIRED_COLUMNS:
        best_match = next(
            (
                header
                for header, normalized in normalized_headers.items()
                if column == normalized or column in normalized
            ),
            None,
        )
        if not best_match:
            raise ValueError(f"Missing required column: {column}.")
        header_map[column] = best_match

    parsed_rows = []
    for row_index, row in enumerate(reader, start=2):
        normalized_values = {
            col: (row.get(header) or "").strip()
            for col, header in header_map.items()
        }

        blank_columns = [col for col in REQUIRED_COLUMNS if not normalized_values.get(col)]
        if blank_columns:
            raise ValueError(
                f"Row {row_index} is missing values for {', '.join(blank_columns)}."
            )

        try:
            amount = float(normalized_values["amount"].replace(",", ""))
        except ValueError:
            raise ValueError(
                f"Invalid amount '{normalized_values['amount']}' on row {row_index}."
            )

        transaction_type = classify_transaction(
            normalized_values["description"],
            normalized_values["category"],
            amount,
        )
        parsed_rows.append(
            {
                "date": normalized_values["date"],
                "description": normalized_values["description"],
                "category": normalized_values["category"],
                "amount": amount,
                "transaction_type": transaction_type,
            }
        )

    if not parsed_rows:
        raise ValueError("CSV contains only a header row; add at least one transaction.")

    return parsed_rows


def fingerprint_transaction(row):
    try:
        getter = row.get
    except AttributeError:
        row = dict(row)
        getter = row.get
    date_val = getter("date") or ""
    desc = getter("description") or ""
    amount = getter("amount")
    try:
        amount_text = f"{float(amount):.2f}"
    except (TypeError, ValueError):
        amount_text = "0.00"
    category = getter("category") or ""
    tx_type = getter("transaction_type") or ""
    return f"{date_val}|{desc}|{amount_text}|{category}|{tx_type}"


@app.route("/")
def home():
    features = [
        "Single-shot CSV import with validation and normalized headers.",
        "Transaction table with pagination, debit/credit shading, and inline totals.",
        "Lightweight styling so the data stays front and center.",
    ]
    planned = [
        "Add monthly or category-based rollups on the Metrics panel.",
        "Introduce automated tests for import + transactions flows.",
        "Expose tagging or memo fields for richer reporting.",
        "Add CSV/Excel exports so reports can be shared from Metrics/Charts.",
        "Make the Charts page interactive with brushing, filters, and tooltips.",
    ]
    tips = [
        "Upload exports once per account to avoid duplicates.",
        "Use the Transactions tab when you want to inspect rows or totals.",
        "Delete `instance/fin_track.db` if you need a fresh dataset.",
    ]
    return render_template(
        "home.html",
        features=features,
        planned=planned,
        tips=tips,
        active_page="home",
        current_timestamp=current_timestamp(),
    )


@app.route("/transactions")
def transactions():
    page = request.args.get("page", 1, type=int)
    selected_categories = request.args.getlist("category")
    type_filter = request.args.get("type_filter")
    search_term = request.args.get("search", "").strip()
    if request.args.get("clear"):
        selected_categories = []
        type_filter = None
        search_term = ""
    db = get_db()
    categories = [row["category"] for row in db.execute("SELECT DISTINCT category FROM transactions ORDER BY category").fetchall()]
    category_options = [(category, category) for category in categories]
    sort_by = request.args.get("sort")
    recurring_rows = db.execute(
        """
        SELECT date, description, amount, category, transaction_type
        FROM transactions
        """
    ).fetchall()
    recurring_candidates = []
    for row in recurring_rows:
        amount = row["amount"] or 0.0
        category = row["category"] or "Uncategorized"
        transaction_type = row["transaction_type"] or classify_transaction(
            row["description"],
            category,
            amount,
        )
        recurring_candidates.append(
            {
                "date": row["date"],
                "description": row["description"],
                "amount": amount,
                "category": category,
                "transaction_type": transaction_type,
            }
        )
    recurring_entries = compute_recurring(recurring_candidates)
    recurring_expenses = [entry for entry in recurring_entries if entry["amount"] < 0]
    most_expensive_recurring = min(recurring_expenses, key=lambda entry: entry["amount"], default=None)
    transactions, summary, page, total_pages, total_count, start_index, end_index, summary_dates = load_transactions(
        page, selected_categories, sort_by, type_filter=type_filter, search_term=search_term, paginate=False
    )
    return render_template(
        "index.html",
        transactions=transactions,
        summary=summary,
        page=page,
        total_pages=total_pages,
        total_count=total_count,
        start_index=start_index,
        end_index=end_index,
        active_page="transactions",
        view_endpoint="transactions",
        filter_categories=categories,
        selected_categories=selected_categories,
        category_options=category_options,
        sort_by=sort_by,
        most_expensive_recurring=most_expensive_recurring,
        type_filter=type_filter,
        search_term=search_term,
        summary_dates=summary_dates,
        current_timestamp=current_timestamp(),
    )


def _snapshot_transactions():
    db = get_db()
    rows = db.execute(
        "SELECT id, date, description, amount, category, transaction_type FROM transactions ORDER BY date DESC"
    ).fetchall()
    transactions = [
            {
                "id": row["id"],
                "date": row["date"],
                "description": row["description"],
                "amount": row["amount"],
                "category": row["category"],
                "transaction_type": row["transaction_type"],
            }
        for row in rows
    ]
    save_transactions_json(transactions)
    return transactions


def _prepare_metrics():
    _snapshot_transactions()
    stored_transactions = load_transactions_from_json()
    metrics_data = compute_metrics(stored_transactions)
    save_metrics_json(metrics_data)
    category_month_matrix = compute_category_month_matrix(stored_transactions)
    return metrics_data, category_month_matrix, stored_transactions


def parse_date(value: str) -> datetime:
    if not value:
        return datetime.min
    cleaned = value.rstrip("Z")
    try:
        return datetime.fromisoformat(cleaned)
    except ValueError:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
            try:
                return datetime.strptime(cleaned[: len(fmt)], fmt)
            except ValueError:
                continue
    return datetime.min


def compute_category_trend_availability(transactions):
    by_month = {}
    for t in transactions:
        cat = _normalize_category_label(t.get("category"))
        dt = parse_date(t.get("date")).replace(day=1)
        key = (cat, dt)
        try:
            amount = float(t.get("amount", 0))
        except (TypeError, ValueError):
            amount = 0.0
        by_month[key] = by_month.get(key, 0) + amount

    category_totals = {}
    for (cat, _), amount in by_month.items():
        category_totals.setdefault(cat, []).append(amount)

    return {cat for cat, arr in category_totals.items() if len(arr) >= 2}


def _build_notifications():
    metrics_data, _, _ = _prepare_metrics()
    today = date.today()
    notifications = []
    for bill in metrics_data.get("bills", []):
        next_expected = parse_date(bill.get("likely_next"))
        if not next_expected:
            continue
        delta = (next_expected.date() - today).days
        if 0 <= delta <= 14:
            notifications.append(
                {
                    "title": f"Upcoming {bill['vendor']}",
                    "detail": bill["likely_next"],
                    "value": bill["frequency"],
                    "expires": bill.get("likely_next"),
                }
            )
    top = metrics_data.get("top_expenses", [])
    if top:
        highest = top[0]
        notifications.append(
            {
                "title": "Largest recent expense",
                "detail": f"{highest['description']} ({highest['category']})",
                "value": f"{highest['amount']:.2f}",
                "expires": highest.get("date"),
            }
        )
    return notifications[:4]


@app.context_processor
def inject_notifications():
    notifications = _build_notifications()
    return {
        "notifications": notifications,
        "notification_count": len(notifications),
    }


@app.route("/metrics")
def metrics():
    metrics_data, _, _ = _prepare_metrics()
    stored_transactions = load_transactions_from_json()
    date_points = [
        parse_date(tx.get("date")) for tx in stored_transactions if tx.get("date")
    ]
    if date_points:
        metrics_date_range = f"{min(date_points).date().isoformat()} – {max(date_points).date().isoformat()}"
    else:
        metrics_date_range = "—"
    return render_template(
        "metrics.html",
        metrics=metrics_data,
        active_page="metrics",
        metrics_date_range=metrics_date_range,
        current_timestamp=current_timestamp(),
    )


@app.route("/logs")
def logs():
    db = get_db()
    entries = db.execute(
        """
        SELECT logged_at, status, rows_processed, rows_inserted, rows_skipped, message
        FROM import_logs
        ORDER BY logged_at DESC
        LIMIT 40
        """
    ).fetchall()
    return render_template(
        "logs.html",
        logs=entries,
        active_page="logs",
        current_timestamp=current_timestamp(),
    )


@app.route("/charts", methods=["GET"])
def charts():
    # load all transactions
    metrics_data, _, stored_transactions = _prepare_metrics()
    cashflow_chart_json = cashflow_over_time_altair(stored_transactions)
    income_expense_chart_json = income_vs_expense_altair(stored_transactions)
    trend_categories = sorted(
        {_normalize_category_label(tx_record.get("category")) for tx_record in stored_transactions}
    )
    trend_selected_category = request.args.get("trend_category")
    if trend_selected_category:
        trend_selected_category = trend_selected_category.strip()
    trend_available = compute_category_trend_availability(stored_transactions)
    if not trend_selected_category:
        if trend_available:
            trend_selected_category = sorted(trend_available)[0]
        elif trend_categories:
            trend_selected_category = trend_categories[0]
    trend_transactions = (
        [
            tx_record
            for tx_record in stored_transactions
            if _normalize_category_label(tx_record.get("category")) == trend_selected_category
        ]
        if trend_selected_category
        else stored_transactions
    )
    trend_chart_json = category_trends_altair(trend_transactions)
    anomaly_chart_json = anomaly_detection_altair(stored_transactions)
    monthly_cashflow_chart_json = monthly_cashflow_altair(stored_transactions)
    expense_trend_chart_json = expense_trend_altair(stored_transactions)
    spending_heatmap_chart_json = spending_heatmap_altair(stored_transactions)
    cumulative_balance_chart_json = cumulative_balance_altair(stored_transactions)
    chart_map = {
        "cashflow": cashflow_chart_json,
        "income_expense": income_expense_chart_json,
        "monthly_flow": monthly_cashflow_chart_json,
        "expense_trend": expense_trend_chart_json,
        "spending_heatmap": spending_heatmap_chart_json,
        "category_trend": trend_chart_json,
        "cumulative_balance": cumulative_balance_chart_json,
        "anomaly": anomaly_chart_json,
    }
    chart_names = {
        "cashflow": "Cashflow Over Time",
        "income_expense": "Income vs Expense",
        "monthly_flow": "Monthly Cash Flow",
        "expense_trend": "Expense Trend",
        "category_trend": "Category Trend",
        "spending_heatmap": "Transaction Heatmap",
        "cumulative_balance": "Cumulative Balance",
        "anomaly": "Anomaly Detection",
    }
    chart_options = [(key, label) for key, label in chart_names.items()]
    explanation_map = {
        "cashflow": (
            "This chart shows your net balance movement over time. Green points "
            "indicate days where income exceeded spending; red points represent "
            "days where spending was higher. The line represents the cumulative "
            "effect of all transactions. Upward trends indicate periods of positive "
            "savings, while downward trends indicate increasing expenses or reduced income. "
            "Follow the trajectory to understand whether you are consistently adding to "
            "your reserves or eroding them over time."
        ),
        "income_expense": (
            "This chart compares monthly income vs. monthly expenses. The green line "
            "tracks total income; the red line tracks total spending. Crossing points "
            "or narrowing gaps indicate periods where expenses approach or exceed income. "
            "Wide separation between lines indicates a healthy financial margin. "
            "Keep an eye on the gap: it tells you how much financial cushion is left each month."
        ),
        "monthly_flow": (
            "This view shows income in green and expenses in red per month, with a "
            "dark blue line overlay for the net cash position. Use it to detect months "
            "where spending overtakes income or when net cash swings sharply."
        ),
        "expense_trend": (
            "Expense trend lines highlight your top categories over time (3-month "
            "rolling average). Watch for slow drifts in dining, transport, or subscriptions "
            "to catch creeping lifestyle inflation."
        ),
        "spending_heatmap": (
            "A daily heatmap showing total spend per day/month. Use it to spot weekend "
            "splurges, bill-due clusters, or consistent mid-month spikes."
        ),
        "category_trend": (
            "This chart displays spending patterns over time for the selected category. "
            "Each point represents total spending for that category in a given month. "
            "Green points indicate increases relative to previous months; red points "
            "indicate decreases. This helps identify seasonal patterns, spikes, or declines "
            "within a single category. That makes it easy to spot whether a category is heating up or cooling off."
        ),
        "cumulative_balance": (
            "Track the direction of your net worth over time, with lines per account (categories) plus a total."
        ),
        "anomaly": (
            "The anomaly chart plots every transaction by date (X-axis) and transaction "
            "amount (Y-axis). The gray points represent normal spending patterns. Red "
            "points are labeled as anomalies using a simple z-score detection rule: these "
            "transactions deviate significantly from the typical amounts observed in their "
            "category or time period. Large red points above the center line indicate "
            "unusually large income spikes. Large red points below the center line represent "
            "unexpected or outlier expenses. Use this chart to identify unusual activity, "
            "errors, or spending patterns that may require investigation. Watch for those "
            "reds to prioritize follow-ups."
        ),
    }
    show_charts = [key for key in request.args.getlist("show_charts") if key in chart_map][:3]
    return render_template(
        "charts.html",
        cashflow_chart_json=cashflow_chart_json,
        income_expense_chart_json=income_expense_chart_json,
        trend_chart_json=trend_chart_json,
        anomaly_chart_json=anomaly_chart_json,
        category_breakdown=metrics_data.get("categories", {}),
        show_charts=show_charts,
        chart_map=chart_map,
        chart_names=chart_names,
        explanation_map=explanation_map,
        trend_categories=trend_categories,
        trend_available=trend_available,
        selected_category=trend_selected_category,
        chart_options=chart_options,
        active_page="charts",
        current_timestamp=current_timestamp(),
    )


@app.route("/expenses")
def expenses():
    metrics_data, _, stored_transactions = _prepare_metrics()
    date_points = [
        parse_date(tx.get("date")) for tx in stored_transactions if tx.get("date")
    ]
    data_span_days = 0
    if date_points:
        data_span_days = (max(date_points) - min(date_points)).days
    bills = detect_bills(stored_transactions)
    db = get_db()
    category_rows = db.execute(
        "SELECT DISTINCT category FROM transactions ORDER BY category"
    ).fetchall()
    categories = [row["category"] or "Uncategorized" for row in category_rows]
    categories = sorted({category for category in categories if category})
    category_options = [(category, category) for category in categories]
    selected_category = request.args.get("category")
    search_term = (request.args.get("search") or "").strip()
    filtered = []
    for bill in bills:
        if selected_category and bill.get("category") != selected_category:
            continue
        if search_term:
            needle = search_term.lower()
            vendor_text = (bill.get("vendor") or "").lower()
            category_text = (bill.get("category") or "").lower()
            if needle not in vendor_text and needle not in category_text:
                continue
        enriched = bill.copy()
        enriched["sparkline_spec"] = bill_sparkline_json(
            [{"date": tx["date"], "amount": tx["amount"]} for tx in bill["transactions"]]
        )
        filtered.append(enriched)
    expense_count = len(filtered)
    return render_template(
        "expenses.html",
        bills=filtered,
        categories=categories,
        selected_category=selected_category,
        search_term=search_term,
        insufficient_data=data_span_days < 30,
        data_span_days=data_span_days,
        active_page="expenses",
        category_options=category_options,
        expense_count=expense_count,
        current_timestamp=current_timestamp(),
    )


@app.route("/import", methods=["GET", "POST"])
def import_csv():
    error = None
    if request.method == "POST":
        file = request.files.get("file")
        if not file or not file.filename:
            error = "Please select a CSV file to upload."
        else:
            db = get_db()
            try:
                rows = parse_csv_rows(file)
            except ValueError as exc:
                log_import_event(db, "validation_error", 0, 0, 0, str(exc))
                db.commit()
                error = str(exc)
            else:
                processed = len(rows)
                existing_fingerprints = {
                    fingerprint_transaction(existing)
                    for existing in db.execute(
                        "SELECT date, description, amount, category, transaction_type FROM transactions"
                    ).fetchall()
                }
                inserted = 0
                skipped = 0
                for row in rows:
                    fingerprint = fingerprint_transaction(row)
                    if fingerprint in existing_fingerprints:
                        skipped += 1
                        continue
                    db.execute(
                        "INSERT INTO transactions (date, description, amount, category, transaction_type) VALUES (?, ?, ?, ?, ?)",
                        (
                            row["date"],
                            row["description"],
                            row["amount"],
                            row["category"],
                            row["transaction_type"],
                        ),
                    )
                    inserted += 1
                status = "success" if inserted else "duplicate"
                message = (
                    f"Imported {inserted} rows; {skipped} duplicates blocked (already existed in earlier imports)."
                    if inserted
                    else f"Imported 0 rows; {processed} rows blocked because they matched prior imports."
                )
                log_import_event(db, status, processed, inserted, skipped, message)
                if inserted:
                    db.commit()
                    return redirect(url_for("transactions"))
                db.commit()
                error = message
    return render_template(
        "import.html",
        error=error,
        active_page="import",
        current_timestamp=current_timestamp(),
    )

@app.before_request
def before_request():
    get_db()

@app.teardown_appcontext
def teardown_db(exception):
    close_db()

@app.cli.command("init-db")
def init_db_command():
    init_db()
    print("Database initialized.")
