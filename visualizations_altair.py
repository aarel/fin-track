import altair as alt
import pandas as pd

from transaction_type import classify_transaction


def _transactions_df(transactions):
    if not transactions:
        return pd.DataFrame(columns=["date", "amount", "category"])
    df = pd.DataFrame(transactions)
    df["date"] = pd.to_datetime(df.get("date"), errors="coerce")
    df["amount"] = pd.to_numeric(df.get("amount"), errors="coerce").fillna(0)
    df["category"] = df.get("category").fillna("Uncategorized")
    if "transaction_type" not in df.columns:
        df["transaction_type"] = df.apply(
            lambda row: classify_transaction(
                row.get("description", ""),
                row.get("category", ""),
                row.get("amount", 0),
            ),
            axis=1,
        )
    return df.dropna(subset=["date"])


def _prepare_dataframe_from_totals(category_totals: dict) -> pd.DataFrame:
    df = pd.DataFrame(
        [(k or "Uncategorized", v) for k, v in category_totals.items()],
        columns=["category", "amount"],
    ).sort_values("amount", ascending=False)
    if df.empty:
        df = pd.DataFrame([{"category": "No data", "amount": 0}])
    return df


def _color_expression():
    return "datum.amount > 0 ? '#4CAF50' : (datum.amount < 0 ? '#E53935' : '#9E9E9E')"


def category_chart_altair(category_totals: dict):
    df = _prepare_dataframe_from_totals(category_totals)
    chart = (
        alt.Chart(df)
        .transform_calculate(color=_color_expression())
        .mark_bar()
        .encode(
            x=alt.X("amount:Q", title="Amount"),
            y=alt.Y("category:N", sort="-x", title="Category"),
            color=alt.Color("color:N", legend=None),
            tooltip=[
                alt.Tooltip("category:N", title="Category"),
                alt.Tooltip("amount:Q", title="Amount", format=",.2f"),
            ],
        )
        .properties(
            width=500,
            height=len(df) * 25 + 50,
            title="Category Breakdown",
        )
        .interactive()
    )
    return chart.to_json()


def expense_share_altair(category_totals: dict):
    df = _prepare_dataframe_from_totals(category_totals)
    total = df["amount"].abs().sum() or 1
    df["share"] = df["amount"].abs() / total
    chart = (
        alt.Chart(df)
        .mark_bar()
        .encode(
            x=alt.X("share:Q", title="Share", axis=alt.Axis(format="%")),
            y=alt.Y("category:N", sort="-x", title="Category"),
            tooltip=[
                alt.Tooltip("category:N", title="Category"),
                alt.Tooltip("share:Q", title="Share", format=".1%"),
                alt.Tooltip("amount:Q", title="Net amount", format=",.2f"),
            ],
        )
        .properties(
            width=500,
            height=len(df) * 25 + 50,
            title="Category share",
        )
        .interactive()
    )
    return chart.to_json()


def category_share_altair(category_totals: dict):
    df = _prepare_dataframe_from_totals(category_totals)
    total = df["amount"].abs().sum() or 1
    df["share"] = df["amount"].abs() / total
    chart = (
        alt.Chart(df)
        .mark_bar(color="#2563eb")
        .encode(
            x=alt.X("share:Q", title="Share", axis=alt.Axis(format="%")),
            y=alt.Y("category:N", sort="-x", title="Category"),
            tooltip=[
                alt.Tooltip("category:N", title="Category"),
                alt.Tooltip("share:Q", title="Share", format=".1%"),
                alt.Tooltip("amount:Q", title="Net amount", format=",.2f"),
            ],
        )
        .properties(
            width=600,
            height=len(df) * 25 + 60,
            title="Category share",
        )
        .interactive()
    )
    return chart.to_json()


def expense_trend_altair(transactions):
    df = _transactions_df(transactions)
    expenses = df[df["amount"] < 0].copy()
    if expenses.empty:
        expenses = pd.DataFrame(
            [{"date": pd.Timestamp.now(), "amount": 0, "category": "No data"}]
        )
    expenses["month"] = expenses["date"].dt.to_period("M").dt.to_timestamp()
    expenses["amount"] = expenses["amount"].abs()
    grouped = (
        expenses.groupby(["category", "month"], as_index=False)
        .agg(amount=("amount", "sum"))
        .sort_values(["category", "month"])
    )
    category_totals = (
        grouped.groupby("category", as_index=False)
        .agg(total=("amount", "sum"))
        .sort_values("total", ascending=False)
    )
    top_categories = set(category_totals.head(6)["category"])
    grouped = grouped[grouped["category"].isin(top_categories)]
    grouped["rolling"] = (
        grouped.groupby("category")["amount"]
        .transform(lambda s: s.rolling(3, min_periods=1).mean())
    )
    chart = (
        alt.Chart(grouped)
        .mark_line(point=True)
        .encode(
            x=alt.X("month:T", title="Month"),
            y=alt.Y("rolling:Q", title="Total spent"),
            color=alt.Color("category:N", legend=None),
            tooltip=[
                alt.Tooltip("month:T", title="Month", format="%Y-%m"),
                alt.Tooltip("category:N", title="Category"),
                alt.Tooltip("rolling:Q", title="3-mo avg", format=",.2f"),
            ],
        )
        .properties(
            width=660,
            height=320,
            title="Expense trend over time (top categories)",
        )
        .interactive()
    )
    return chart.to_json()


def spending_heatmap_altair(transactions):
    df = _transactions_df(transactions)
    if df.empty:
        df = pd.DataFrame(
            [{"date": pd.Timestamp.now(), "amount": 0, "category": "No data"}]
        )
    df["day"] = df["date"].dt.day
    df["month_label"] = df["date"].dt.strftime("%Y-%m")
    heatmap = (
        alt.Chart(df)
        .transform_aggregate(
            amount="sum(amount)",
            groupby=["month_label", "day"],
        )
        .mark_rect()
        .encode(
            x=alt.X("day:O", title="Day of Month"),
            y=alt.Y("month_label:N", title="Month"),
            color=alt.Color(
                "amount:Q",
                scale=alt.Scale(scheme="reds"),
                title="Spend",
            ),
            tooltip=[
                alt.Tooltip("month_label:N", title="Month"),
                alt.Tooltip("day:O", title="Day"),
                alt.Tooltip("amount:Q", title="Total spent", format=",.2f"),
            ],
        )
        .properties(
            width=660,
            height=320,
            title="Transaction heatmap",
        )
        .interactive()
    )
    return heatmap.to_json()


def cumulative_balance_altair(transactions):
    df = _transactions_df(transactions)
    if df.empty:
        df = pd.DataFrame(
            [{"date": pd.Timestamp.now(), "amount": 0, "category": "Total"}]
        )
    df["date"] = pd.to_datetime(df["date"])
    df["account"] = df["category"].fillna("Uncategorized")
    running = (
        df.groupby(["account", "date"], as_index=False)
        .agg(amount=("amount", "sum"))
        .sort_values(["account", "date"])
    )
    running["balance"] = running.groupby("account")["amount"].cumsum()
    overall = (
        running.groupby("date", as_index=False)
        .agg(balance=("balance", "sum"))
        .sort_values("date")
    )
    running["type"] = running["account"]
    overall["type"] = "Total Net"
    combined = pd.concat([running, overall], ignore_index=True, sort=False)
    chart = (
        alt.Chart(combined)
        .mark_line(point=True)
        .encode(
            x=alt.X("date:T", title="Date"),
            y=alt.Y("balance:Q", title="Balance"),
            color=alt.Color("type:N", legend=None),
            tooltip=[
                alt.Tooltip("date:T", title="Date", format="%Y-%m-%d"),
                alt.Tooltip("type:N", title="Account"),
                alt.Tooltip("balance:Q", title="Balance", format=",.2f"),
            ],
        )
        .properties(
            width=660,
            height=320,
            title="Cumulative net worth over time",
        )
        .interactive()
    )
    return chart.to_json()


def cashflow_over_time_altair(transactions):
    df = _transactions_df(transactions)
    if df.empty:
        df = pd.DataFrame(
            [{"date": pd.Timestamp.now(), "amount": 0, "category": "No data"}]
        )
    daily = (
        df.groupby(df["date"].dt.normalize())
        .agg(net=("amount", "sum"))
        .reset_index()
        .rename(columns={"date": "date"})
        .sort_values("date")
    )
    daily["running"] = daily["net"].cumsum()
    daily["direction"] = daily["net"].apply(lambda value: "up" if value >= 0 else "down")
    chart = (
        alt.Chart(daily)
        .mark_line(point=True)
        .encode(
            x=alt.X("date:T", title="Date"),
            y=alt.Y("running:Q", title="Cumulative balance"),
            color=alt.Color(
                "direction:N",
                scale=alt.Scale(domain=["up", "down"], range=["#2ecc71", "#e74c3c"]),
                legend=None,
            ),
            tooltip=[
                alt.Tooltip("date:T", title="Date", format="%Y-%m-%d"),
                alt.Tooltip("net:Q", title="Daily net", format=",.2f"),
                alt.Tooltip("running:Q", title="Running total", format=",.2f"),
            ],
        )
        .properties(width=660, height=320, title="Cashflow over time")
        .interactive()
    )
    return chart.to_json()


def monthly_cashflow_altair(transactions):
    df = _transactions_df(transactions)
    if df.empty:
        df = pd.DataFrame(
            [{"date": pd.Timestamp.now(), "amount": 0, "category": "No data"}]
        )
    df["month"] = df["date"].dt.to_period("M").dt.to_timestamp()
    df["flow"] = df["amount"].apply(lambda amt: "Income" if amt >= 0 else "Expense")
    monthly = (
        df.groupby(["month", "flow"], as_index=False)
        .agg(amount=("amount", "sum"))
        .sort_values(["month", "flow"])
    )
    net = (
        monthly.groupby("month", as_index=False)
        .agg(net=("amount", "sum"))
        .sort_values("month")
    )
    bar = (
        alt.Chart(monthly)
        .mark_bar()
        .encode(
            x=alt.X("month:T", title="Month"),
            y=alt.Y("amount:Q", title="Amount"),
            color=alt.Color(
                "flow:N",
                scale=alt.Scale(domain=["Income", "Expense"], range=["#4CAF50", "#E53935"]),
                legend=None,
            ),
            tooltip=[
                alt.Tooltip("month:T", title="Month", format="%Y-%m"),
                alt.Tooltip("flow:N", title="Flow"),
                alt.Tooltip("amount:Q", title="Amount", format=",.2f"),
            ],
        )
    )
    line = (
        alt.Chart(net)
        .mark_line(color="#2563eb", size=3)
        .encode(
            x="month:T",
            y="net:Q",
            tooltip=[
                alt.Tooltip("month:T", title="Month", format="%Y-%m"),
                alt.Tooltip("net:Q", title="Net cash", format=",.2f"),
            ],
        )
    )
    chart = (bar + line).properties(
        width=660, height=320, title="Monthly cash flow (income vs. expenses)"
    )
    return chart.to_json()


def income_vs_expense_altair(transactions):
    df = _transactions_df(transactions)
    if df.empty:
        df = pd.DataFrame(
            [{"date": pd.Timestamp.now(), "amount": 0, "category": "No data"}]
        )
    df["flow"] = df["amount"].apply(lambda amt: "Income" if amt >= 0 else "Expense")
    df["abs_amount"] = df["amount"].abs()
    df["month"] = df["date"].dt.to_period("M").dt.to_timestamp()
    monthly = (
        df.groupby(["month", "flow"], as_index=False)
        .agg(amount=("abs_amount", "sum"))
        .sort_values(["month", "flow"])
    )
    chart = (
        alt.Chart(monthly)
        .mark_line(point=True)
        .encode(
            x=alt.X("month:T", title="Month"),
            y=alt.Y("amount:Q", title="Amount"),
            color=alt.Color(
                "flow:N",
                scale=alt.Scale(domain=["Income", "Expense"], range=["#4CAF50", "#E53935"]),
                legend=None,
            ),
            tooltip=[
                alt.Tooltip("month:T", title="Month", format="%Y-%m"),
                alt.Tooltip("flow:N", title="Flow"),
                alt.Tooltip("amount:Q", title="Amount", format=",.2f"),
            ],
        )
        .properties(width=660, height=320, title="Income vs Expense")
        .interactive()
    )
    return chart.to_json()


def category_trends_altair(transactions):
    df = _transactions_df(transactions)
    if df.empty:
        df = pd.DataFrame(
            [{"date": pd.Timestamp.now(), "amount": 0, "category": "No data"}]
        )
    df["month"] = df["date"].dt.to_period("M").dt.to_timestamp()
    grouped = (
        df.groupby(["category", "month"], as_index=False)
        .agg(amount=("amount", "sum"))
        .sort_values(["category", "month"])
    )
    if grouped.empty:
        grouped = pd.DataFrame(
            [{"category": "No data", "month": pd.Timestamp.now(), "amount": 0}]
        )
    monthly = (
        grouped.groupby("month", as_index=False)
        .agg(amount=("amount", "sum"))
        .sort_values("month")
    )
    monthly["direction"] = monthly["amount"].diff().fillna(0).apply(
        lambda x: "up" if x >= 0 else "down"
    )
    line_layer = (
        alt.Chart(monthly)
        .mark_line(color="#888888", strokeWidth=2)
        .encode(
            x=alt.X("month:T", title="Month"),
            y=alt.Y("amount:Q", title="Amount"),
            tooltip=[
                alt.Tooltip("month:T", title="Month", format="%Y-%m"),
                alt.Tooltip("amount:Q", title="Amount", format=",.2f"),
            ],
        )
    )
    point_layer = (
        alt.Chart(monthly)
        .mark_circle(size=60)
        .encode(
            x="month:T",
            y="amount:Q",
            color=alt.Color(
                "direction:N",
                scale=alt.Scale(domain=["up", "down"], range=["#2ecc71", "#e74c3c"]),
                legend=None,
            ),
        )
    )
    chart = (line_layer + point_layer).properties(
        width="container",
        height=300,
        title="Category trend",
    )
    return chart.to_json()


def bill_sparkline_json(transactions):
    df = pd.DataFrame(transactions)
    if "category" not in df.columns:
        df["category"] = "Uncategorized"
    df["date"] = pd.to_datetime(df.get("date"), errors="coerce")
    df["amount"] = pd.to_numeric(df.get("amount"), errors="coerce").fillna(0)
    if df.empty:
        df = pd.DataFrame([{"date": pd.Timestamp.now(), "amount": 0}])
    df = df.sort_values("date")
    chart = (
        alt.Chart(df)
        .mark_line(color="#2563eb", interpolate="monotone")
        .encode(
            x=alt.X("date:T", title=None),
            y=alt.Y("amount:Q", title=None),
            tooltip=[
                alt.Tooltip("date:T", title="Date", format="%Y-%m-%d"),
                alt.Tooltip("amount:Q", title="Amount", format=",.2f"),
            ],
        )
        .properties(width=180, height=70)
        .configure_view(strokeOpacity=0)
    )
    return chart.to_json()


def anomaly_detection_altair(transactions):
    df = _transactions_df(transactions)
    if df.empty:
        df = pd.DataFrame(
            [{"date": pd.Timestamp.now(), "amount": 0, "category": "No data"}]
        )
    if "transaction_type" not in df.columns:
        df["transaction_type"] = df.apply(
            lambda row: classify_transaction(
                row.get("description", ""),
                row.get("category", ""),
                row.get("amount", 0),
            ),
            axis=1,
        )
    mean = df["amount"].mean()
    std = df["amount"].std(ddof=0) or 1
    df["zscore"] = (df["amount"] - mean) / std
    df["flag"] = df["zscore"].abs() > 2
    df["color_label"] = df["flag"].apply(lambda flag: "Anomaly" if flag else "Normal")
    chart = (
        alt.Chart(df)
        .mark_circle(size=60)
        .encode(
            x=alt.X("date:T", title="Date"),
            y=alt.Y("amount:Q", title="Amount"),
            color=alt.Color(
                "color_label:N",
                scale=alt.Scale(domain=["Normal", "Anomaly"], range=["#9E9E9E", "#E53935"]),
                legend=None,
            ),
            tooltip=[
                alt.Tooltip("date:T", title="Date", format="%Y-%m-%d"),
                alt.Tooltip("category:N", title="Category"),
                alt.Tooltip("amount:Q", title="Amount", format=",.2f"),
                alt.Tooltip("zscore:Q", title="Z-score", format=".2f"),
            ],
        )
        .properties(width=660, height=320, title="Anomaly detection")
        .interactive()
    )
    return chart.to_json()
