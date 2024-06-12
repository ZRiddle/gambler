

def round_amount(amount: float) -> float:
    """Round the amount to whole numbers to avoid suspicion."""
    if amount <= 5:
        return amount
    if amount < 10:
        return 5.0
    if amount < 100:
        # round to the nearest 10 that is less than the amount
        return amount - amount % 10
    # Otherwise round to the nearest 25
    return amount - amount % 25

