def classify_transaction(description: str, category: str, amount: float) -> str:
    if amount >= 0:
        return "income"
    return "expense"
