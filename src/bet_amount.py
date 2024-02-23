"""Module to compute bet amount."""
from src import odds
from src.db import Line, PodAlert

DEFAULT_BET_AMOUNT = 60
BET_AMOUNT_BY_SPORT_ID = {
    1: 70,  # Soccer
    2: 50,  # Tennis
    3: 80,  # Basketball
    4: 50,  # Hockey
}


def is_exact_value_match(line: Line, alert: PodAlert) -> bool:
    """Check if the line value matches the alert."""
    if line.market == "MoneyLine":
        return True
    # Make sure the sign is the same
    if float(line.value) * float(alert.points) < 0:
        return False
    return float(line.value) - float(alert.points) == 0


def get_bet_amount(line: Line, alert: PodAlert) -> float:
    """Get bet amount."""
    # TODO - pull out constants to config.
    if line.last_odds > 500:
        # Assume this is bad scraping
        return 1.0
    ev = odds.compute_ev_profit(int(line.last_odds), int(alert.no_vig_price))
    amount = BET_AMOUNT_BY_SPORT_ID.get(alert.sport_id, DEFAULT_BET_AMOUNT)

    if line.event.sport_id == 1 and line.market != "Total":
        amount = amount * 0.5

    # Add multiplier based on difference from spread
    if not is_exact_value_match(line, alert):
        amount *= 0.10

    # Add multiplier based on odds
    if line.last_odds >= 400:
        amount *= 0.2
    if line.last_odds >= 300:
        amount *= 0.5
    elif line.last_odds >= 250:
        amount *= 0.7
    elif line.last_odds >= 200:
        amount *= 0.8
    elif line.last_odds >= 150:
        amount *= 0.95

    # Add multiplier based on EV
    if ev > 0.20:
        amount *= 2
    elif ev > 0.16:
        amount *= 1.8
    elif ev > 0.12:
        amount *= 1.6
    elif ev > 0.75:
        amount *= 1.4
    elif ev > 0.04:
        amount *= 1.1
    elif ev < 0.02:
        amount *= 0.85

    if line.book_id == 4:
        # Everygame...
        amount *= 0.35

    return round(amount, 2)
