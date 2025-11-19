from typing import Dict

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt

from utils.image_encoder import figure_to_base64


def _close_and_encode(fig: plt.Figure) -> str:
    encoded = figure_to_base64(fig)
    plt.close(fig)
    return encoded


def create_category_chart(category_totals: Dict[str, float], show_all: bool = False, top_n: int = 10) -> str:
    """
    Build a horizontal bar chart.
    - If show_all is False: display only top_n categories by total.
    - If show_all is True: display all categories.
    - Rescale automatically based on filtered set.
    """

    # sort categories largest → smallest
    items = sorted(category_totals.items(), key=lambda x: x[1], reverse=True)

    # limit to top_n unless showing all
    if not show_all:
        items = items[:top_n]

    categories = [name for name, value in items]
    values = [value for name, value in items]

    # dynamic height: 0.4 per category
    height = max(4, len(categories) * 0.4)
    fig, ax = plt.subplots(figsize=(10, height), dpi=120)

    ax.barh(categories, values, color="#cc4444")
    ax.set_xlabel("Amount")
    ax.set_title("Current category breakdown")

    plt.tight_layout()

    encoded = figure_to_base64(fig)
    plt.close(fig)
    return encoded


def line_chart_monthly(monthly_totals: Dict[str, float]) -> str:
    months = sorted(monthly_totals.keys())
    values = [monthly_totals[month] for month in months]
    fig, ax = plt.subplots(figsize=(9, 5), dpi=150)
    if not months:
        ax.text(0.5, 0.5, "No monthly data", ha="center", va="center")
        ax.set_axis_off()
    else:
        ax.plot(months, values, marker="o", linewidth=2)
        ax.set_xticks(range(len(months)))
        ax.set_xticklabels(months, rotation=45, ha="right")
        ax.set_ylabel("Net amount")
        ax.set_title("Monthly cash flow")
        ax.grid(True, linestyle="--", alpha=0.4)
    fig.tight_layout()
    return _close_and_encode(fig)


def bar_chart_inflow_outflow(inflows: float, outflows: float) -> str:
    fig, ax = plt.subplots(figsize=(6, 5), dpi=150)
    labels = ["Inflows", "Outflows"]
    values = [inflows, abs(outflows)]
    colors = ["#0f9d58", "#dc2626"]
    ax.bar(labels, values, color=colors)
    ax.set_title("Inflows vs Outflows")
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    for index, value in enumerate(values):
        ax.text(index, value + max(values) * 0.01, f"{value:,.2f}", ha="center")
    fig.tight_layout()
    return _close_and_encode(fig)


def stacked_bar_category_month(category_month_matrix: Dict[str, Dict[str, float]]) -> str:
    categories = sorted(category_month_matrix.keys())
    months = sorted({month for months in category_month_matrix.values() for month in months})
    fig, ax = plt.subplots(figsize=(10, 6), dpi=150)
    if not categories or not months:
        ax.text(0.5, 0.5, "No category-month data", ha="center", va="center")
        ax.set_axis_off()
    else:
        bottoms = [0] * len(months)
        for category in categories:
            values = [category_month_matrix.get(category, {}).get(month, 0) for month in months]
            ax.bar(months, values, bottom=bottoms, label=category)
            bottoms = [bottoms[idx] + values[idx] for idx in range(len(values))]
        ax.set_xticks(range(len(months)))
        ax.set_xticklabels(months, rotation=45, ha="right")
        ax.set_title("Category contributions over time")
        ax.legend(loc="upper left", bbox_to_anchor=(1.02, 1), borderaxespad=0)
    fig.subplots_adjust(left=0.08, right=0.78, top=0.95, bottom=0.25)
    return _close_and_encode(fig)
