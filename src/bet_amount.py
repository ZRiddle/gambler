"""Module to compute bet amount."""
from src.utils import odds
from src.const import Market
from src.db import Line, PodAlert

DEFAULT_BET_AMOUNT = 60
PROFITABLE_BET_MULTIPLIER = 1.1
GOOD_LEAGUE_MULTIPLIER = 3.0
BET_MULT_BY_SPORT_ID = {
    1: 1.0,  # Soccer
    2: 0.6,  # Tennis
    3: 1.1,  # Basketball
    4: 0.9,  # Hockey
    5: 1.1,  # Volleyball
}
BOOK_MULTIPLIER = {
    1: 1.5,  # Bovada
    3: 1.7,  # BetOnline
    4: 3.0,  # Everygame - soft-banned :(
    6: 0.9,  # BetWhale
    7: 0.8,  # SBetting
}

GOOD_LEAGUES = [
    # Basketball
    "B League",
    "KBL",
    "NBA",
    "NBL",
    "NCAA",
    "NCAA - NIT",
    "PBA Cup",
    "TBL2",

    # Baseball
    "MLB",
    "MLB Spring Training",

    # Hockey
    "NHL",

    # Soccer
    "1. Bundesliga",
    "2. Bundesliga Women",
    "3. Liga",
    "CFL",
    "Copa Argentina",
    "Club Friendlies",
    "Copa do Brasil",
    "Copa de la Liga Profesional",
    "CONCACAF Champions Cup",
    "Division Profesional",
    "Eredivisie",
    "FA Cup",
    "FNL",
    "Indian Super League",
    "J1 League",
    "J2 League",
    "LaLiga 2",
    "League One",
    "Liga 1",
    "Ligue 1",
    "LOI Premier Division",
    "MLS",
    "National League",
    "NSW NPL",
    "Premier League 2 U21",
    "Primera Division",
    "Queensland NPL Women",
    "Serie C, Group B",
    "Superliga",
    "Super Lig",
    "Stars League",
    "Segunda Division",
    "Tercera Division RFEF",
    "UEFA Europa League",
]

def is_exact_value_match(line: Line, alert: PodAlert) -> bool:
    """Check if the line value matches the alert."""
    if line.market == Market.MONEYLINE:
        return True
    # Make sure the sign is the same
    if float(line.value) * float(alert.points) < 0:
        return False
    return float(line.value) - float(alert.points) == 0


def get_bet_amount(line: Line, alert: PodAlert) -> float:
    """Get bet amount."""
    # Add multiplier based on difference from value
    if not is_exact_value_match(line, alert):
        return 0

    if line.last_odds > 450:
        # Assume this is bad scraping
        return 1.0

    ev = odds.compute_ev_profit(int(line.last_odds), int(alert.no_vig_price))
    amount = BET_MULT_BY_SPORT_ID.get(alert.sport_id, 1.0) * DEFAULT_BET_AMOUNT

    # EveryGame Soccer spreads have a draw line...
    if line.book_id == 4 and line.event.sport_id == 1 and line.market == Market.SPREAD:
        return 0

    if line.market == Market.MONEYLINE and line.event.sport_id == 1:
        # Hockey and Soccer moneylines is risky right now because it might include draw or not.
        amount = amount * 0.5

    if is_profitable_bet(line):
        amount *= PROFITABLE_BET_MULTIPLIER

    if line.event.league not in GOOD_LEAGUES:
        amount *= GOOD_LEAGUE_MULTIPLIER

    # Add multiplier based on odds
    if line.last_odds >= 400:
        amount *= 0.2
    elif line.last_odds >= 350:
        amount *= 0.3
    elif line.last_odds >= 300:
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
        amount *= 1.33
    elif ev > 0.16:
        amount *= 1.3
    elif ev > 0.12:
        amount *= 1.25
    elif ev > 0.08:
        amount *= 1.15
    elif ev > 0.06:
        amount *= 1.1
    elif ev > 0.04:
        amount *= 1.05
    elif ev <= 0.01:
        amount *= 0.45
    elif ev < 0.025:
        amount *= 0.70

    book_mult = BOOK_MULTIPLIER.get(line.book_id, 1.0)
    amount *= book_mult

    return round(amount, 2)


def is_profitable_bet(line: Line) -> bool:
    """Check if the line is profitable."""
    # Basketball MoneyLines and Soccer Spreads+Totals have been VERY good
    if line.event.sport_id == 3 and line.market == Market.MONEYLINE and not line.has_draw_line:
        return True
    if line.event.sport_id == 1 and line.market in [Market.TOTAL, Market.SPREAD]:
        return True
    return False
