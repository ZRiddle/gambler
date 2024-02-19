"""Module to compute bet amount."""
from src import odds
from src.db import Line, PodAlert

DEFAULT_BET_AMOUNT = 20
BET_AMOUNT_BY_SPORT_ID = {
    1: 17,  # Soccer
    2: 6,  # Tennis
}


def is_exact_value_match(line: Line, alert: PodAlert) -> bool:
    """Check if the line value matches the alert."""
    if line.market == "MoneyLine":
        return True
    # Make sure the sign is the same
    if float(line.value) * float(alert.points) < 0:
        return False
    return float(line.value) - float(alert.points) == 0


def get_bet_amount(line: Line, alert: PodAlert, n_lines: int = 1) -> float:
    """Get bet amount."""
    # TODO - pull out constants to config.
    ev = odds.compute_ev_profit(int(line.last_odds), int(alert.no_vig_price))
    amount = BET_AMOUNT_BY_SPORT_ID.get(line.sport_id, DEFAULT_BET_AMOUNT)

    # Add multiplier based on difference from spread
    if not is_exact_value_match(line, alert):
        amount *= 0.25

    # Add multiplier based on odds
    if line.last_odds >= 250:
        amount *= 0.2
    elif line.last_odds >= 200:
        amount *= 0.5
    elif line.last_odds >= 150:
        amount *= 0.7

    # Add multiplier based on number of lines
    if n_lines > 1:
        amount *= 0.7

    # Add multiplier based on EV
    if ev > 20:
        amount *= 1.6
    elif ev > 10:
        amount *= 1.3
    elif ev > 5:
        amount *= 1.1

    return round(amount, 2)
