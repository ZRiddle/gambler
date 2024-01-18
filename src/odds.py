"""Utils for odds."""


def american_to_perc(american_odds: int) -> float:
    """Convert american odds to a percentage"""
    if american_odds < 0:
        return american_odds / (american_odds - 100)
    return 100 / (100 + american_odds)


def decimal_to_american(decimal_odds: float) -> int:
    if decimal_odds < 2:
        return int(-100 / (decimal_odds - 1))
    return int((decimal_odds - 1) * 100)


def compute_match_bet(odds1: int, odds2: int) -> float:
    perc1 = american_to_perc(odds1)
    perc2 = american_to_perc(odds2)
    return 1 / (perc1 + perc2) - 1
