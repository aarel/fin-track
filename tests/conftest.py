from datetime import datetime

import pytest


@pytest.fixture
def sample_transactions():
    """Sample transaction list covering recurring & multi-category scenarios."""
    return [
        {
            "id": 1,
            "date": "2023-01-05",
            "description": "MONTHLY SERVICE",
            "amount": -100.0,
            "category": "Utilities",
            "transaction_type": "expense",
        },
        {
            "id": 2,
            "date": "2023-02-05",
            "description": "MONTHLY SERVICE",
            "amount": -102.0,
            "category": "Utilities",
            "transaction_type": "expense",
        },
        {
            "id": 3,
            "date": "2023-03-05",
            "description": "MONTHLY SERVICE",
            "amount": -99.5,
            "category": "Utilities",
            "transaction_type": "expense",
        },
        {
            "id": 4,
            "date": "2023-04-05",
            "description": "MONTHLY SERVICE",
            "amount": -101.0,
            "category": "Utilities",
            "transaction_type": "expense",
        },
        {
            "id": 5,
            "date": "2023-01-15",
            "description": "STARBUCKS",
            "amount": -5.5,
            "category": "Food & Dining",
            "transaction_type": "expense",
        },
        {
            "id": 6,
            "date": "2023-02-16",
            "description": "STARBUCKS",
            "amount": -6.0,
            "category": "Food & Dining",
            "transaction_type": "expense",
        },
        {
            "id": 7,
            "date": "2023-01-25",
            "description": "PAYCHECK",
            "amount": 2000.0,
            "category": "Income",
            "transaction_type": "income",
        },
        {
            "id": 8,
            "date": "2023-03-25",
            "description": "PAYCHECK",
            "amount": 2000.0,
            "category": "Income",
            "transaction_type": "income",
        },
        {
            "id": 9,
            "date": "2023-02-28",
            "description": "RIDE SHARE",
            "amount": -50.0,
            "category": "Auto & Transport",
            "transaction_type": "expense",
        },
        {
            "id": 10,
            "date": "2023-02-10",
            "description": "REFUND",
            "amount": 10.5,
            "category": "Refunds",
            "transaction_type": "income",
        },
    ]
