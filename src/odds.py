"""Utils for odds."""
from typing import Union


def guess_odds_type_to_american(odds: Union[str, int, float]) -> int:
    """Guess the type of odds and convert to american."""
    if isinstance(odds, str) and odds.lower() in ["even", "evens", "pk", "pick'em"]:
        return 100
    if isinstance(odds, int):
        return odds
    if isinstance(odds, float) or "." in odds:
        return decimal_to_american(float(odds))
    if "/" in odds:
        return fractional_to_american(odds)
    return int(odds)


def fractional_to_american(odds: str) -> int:
    num, dem = [int(x) for x in odds.split("/")]
    if num == 0 or dem == 0:
        return 0
    if num >= dem:
        return int(num * 100 / dem)
    return int(dem * -100 / num)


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
