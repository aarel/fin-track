from bills_detector import detect_bills


def test_detect_bills_identifies_recurring_vendor(sample_transactions):
    bills = detect_bills(sample_transactions)
    vendor_names = {bill["vendor"] for bill in bills}
    assert "MONTHLY SERVICE" in vendor_names

    monthly_bill = next(
        bill for bill in bills if bill["vendor"] == "MONTHLY SERVICE"
    )
    # Median amount should reflect the signed average (expense)
    assert monthly_bill["median_amount"] < 0
    assert monthly_bill["frequency"] >= 3
    assert monthly_bill["category"] == "Utilities"
