from app import compute_category_trend_availability
from metrics import compute_category_month_matrix, compute_metrics


def test_compute_category_month_matrix_sums_by_month(sample_transactions):
    matrix = compute_category_month_matrix(sample_transactions)
    assert "Utilities" in matrix
    assert matrix["Utilities"]["2023-01"] == -100.0
    assert matrix["Utilities"]["2023-04"] == -101.0
    assert matrix["Food & Dining"]["2023-02"] == -6.0


def test_compute_category_trend_availability_requires_two_months(sample_transactions):
    availability = compute_category_trend_availability(sample_transactions)
    assert "Utilities" in availability
    assert "Food & Dining" in availability
    assert "Income" in availability


def test_compute_metrics_includes_detected_bills(sample_transactions):
    metrics = compute_metrics(sample_transactions)
    vendors = {bill["vendor"] for bill in metrics["bills"]}
    assert "MONTHLY SERVICE" in vendors
