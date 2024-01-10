"""Utils for odds."""


def american_to_perc(american_odds: int) -> float:
    """Convert american odds to a percentage"""
    if american_odds < 0:
        return american_odds / (american_odds - 100)
    return 100 / (100 + american_odds)
