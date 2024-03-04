"""Module to compute bet amount."""
from src import odds
from src.db import Line, PodAlert

DEFAULT_BET_AMOUNT = 50
PROFITABLE_BET_MULTIPLIER = 1.5
BET_MULT_BY_SPORT_ID = {
    1: 1.1,  # Soccer
    2: 1.0,  # Tennis
    3: 1.3,  # Basketball
    4: 0.9,  # Hockey
    5: 1.1,  # Volleyball
}
BOOK_MULTIPLIER = {
    1: 1.6,  # Bovada
    3: 2.0,  # BetOnline
    4: 0.8,  # Everygame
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
    amount = BET_MULT_BY_SPORT_ID.get(alert.sport_id, 1.0) * DEFAULT_BET_AMOUNT

    # Betonline Soccer spreads have a draw line...
    if line.book_id == 4 and line.event.sport_id == 1 and line.market == "Spread":
        return 0

    if line.market == "MoneyLine" and line.event.sport_id in (1, 4):
        # Hockey and Soccer moneylines is risky because it might include draw or not.
        amount = amount * 0.1
    elif line.event.sport_id == 3 and line.market == "Total":
        # Basketball Total has been unprofitable
        # need to check if statistically significant
        amount = amount * 0.5

    if is_profitable_bet(line):
        amount *= PROFITABLE_BET_MULTIPLIER

    # Add multiplier based on difference from value
    if not is_exact_value_match(line, alert):
        amount *= 0.10

    # Add multiplier based on odds
    if line.last_odds >= 400:
        amount *= 0.2
    if line.last_odds >= 300:
        amount *= 0.4
    elif line.last_odds >= 250:
        amount *= 0.7
    elif line.last_odds >= 200:
        amount *= 0.8
    elif line.last_odds >= 150:
        amount *= 0.9
    elif line.last_odds <= -120:
        amount *= 1.3

    # Add multiplier based on EV
    if ev > 0.35:
        # Probably too good to be true
        amount *= 0.3
    elif ev > 0.20:
        amount *= 2.2
    elif ev > 0.16:
        amount *= 1.9
    elif ev > 0.12:
        amount *= 1.7
    elif ev > 0.08:
        amount *= 1.5
    elif ev > 0.06:
        amount *= 1.3
    elif ev < 0.025:
        amount *= 0.70

    book_mult = BOOK_MULTIPLIER.get(line.book_id, 1.0)
    amount *= book_mult

    return round(amount, 2)


def is_profitable_bet(line: Line) -> bool:
    """Check if the line is profitable."""
    # Basketball MoneyLines and Soccer Totals have been VERY good
    if line.event.sport_id == 3 and line.market == "MoneyLine":
        return True
    if line.event.sport_id == 1 and line.market == "Total":
        return True
    return False
