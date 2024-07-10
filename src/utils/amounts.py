

def round_amount(amount: float) -> float:
    """Round the amount to whole numbers to avoid suspicion."""
    if amount <= 5:
        return amount
    if amount < 10:
        return 5.0
    if amount < 30:
        # round to the nearest 5 that is less than the amount
        return amount - amount % 5
    if amount < 60:
        # round to the nearest 10 that is less than the amount
        return amount - amount % 10
    if amount < 400:
        # round to the nearest 25 that is less than the amount
        return amount - amount % 25
    if amount < 1000:
        # round to the nearest 50 that is less than the amount
        return amount - amount % 50
    # otherwise, round to the nearest 100 that is less than the amount
    return amount - amount % 100

