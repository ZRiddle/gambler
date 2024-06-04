"""Module to compute bet amount."""
from src import global_config as conf
from src.const import Market
from src.db import Line, PodAlert
from src.ml import predict as ml_predict
from src.ml.core import logger as ml_logger
from src.utils import odds
from src.utils.config import Config

config = Config("../config.toml").get_config()
bet_config = config.get("bet_config", {})
books = config.get("books", {})
sports = config.get("sports", {})

DEFAULT_BET_AMOUNT = bet_config.get("default_bet_amount", 1.0)
GOOD_LEAGUE_MULTIPLIER = bet_config.get("good_league_multiplier", 1.3)
BET_MULT_BY_SPORT_ID = {
    1: sports['soccer'].get('multiplier', 1.0),  # Soccer
    2: sports['tennis'].get('multiplier', 1.0),  # Tennis
    3: sports['basketball'].get('multiplier', 1.0),  # Basketball
    4: sports['hockey'].get('multiplier', 1.0),  # Hockey
    5: sports['volleyball'].get('multiplier', 1.0),  # Volleyball
    6: sports['handball'].get('multiplier', 1.0),  # Handball
    7: sports['football'].get('multiplier', 1.0),  # Football
    8: sports['mma'].get('multiplier', 1.0),  # MMA
    9: sports['baseball'].get('multiplier', 1.0),  # Baseball
}

BOOK_MULTIPLIER = {
    1: books['bovada'].get('multiplier', 1.0),  # Bovada
    3: books['betonline'].get('multiplier', 1.0),  # BetOnline
    4: books['everygame'].get('multiplier', 1.0),  # Everygame
    5: books['nitro'].get('multiplier', 1.0),  # Nitro
    6: books['betwhale'].get('multiplier', 1.0),  # BetWhale
    7: books['betonline'].get('multiplier', 1.0),  # BetOnline
}

MIN_BET_LIMIT_BY_BOOK = {
    1: books['bovada'].get('min_bet_limit', 999),  # Bovada
    3: books['betonline'].get('min_bet_limit', 999),  # BetOnline
    4: books['everygame'].get('min_bet_limit', 999),  # Everygame
    5: books['nitro'].get('min_bet_limit', 999),  # Nitro
    6: books['betwhale'].get('min_bet_limit', 999),  # BetWhale
    7: books['betonline'].get('min_bet_limit', 999),  # BetOnline
}


GOOD_LEAGUES = [
    # Basketball
    "Japan B League",
    "KBL",
    "NBA",
    "NBB",
    "NBL",
    "NCAA",
    "NCAA - NIT",
    "PBA Cup",
    "PBA Philippine Cup",
    "TBL2",

    # Baseball
    "MLB",
    "MLB Spring Training",
    "KBO",
    "Japan Pro Baseball",
    "South Korea KBO League",

    # Tennis
    "Sarasota",

    # Hockey
    "NHL",

    # Soccer
    "Italy Serie A",
    "Italy Serie B",
    "Dutch Eredivisie",
    "Austria Superliga",
    "England League 1",
    "Ecuador Liga Pro",
    "Switzerland Challenge League",
    "South Korea K-League 1",
    "France Ligue 2",
    "Qatar Stars League",
    "South Africa PSL",
    "Denmark Superliga",
    "Sweden Allsvenskan",
    "England FA Cup",
    "Eerste Divisie",
    "Belgium Pro League",
    "UEFA Europa Conference League",
    "Peru Liga 1",
    "Slovenia Prva Liga",
    "Germany Bundesliga 2",
    "India Super League",
    "Portugal Primeira Liga",
    "Paraguay Primera Division",
    "Argentina Cup de la Liga Profesional",
    "Colombia Primera A",
    "Slovakia Superliga",
    "Russia Premier League",
    "Northern Ireland Premiership",
    "A Lyga",
    "CONCACAF Champions Cup",
    "Portugal Liga Pro",
    "Scotland Championship",
    "Finland Ykkonen",
    "Primera Division",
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
    if line.last_odds > 450:
        # risky business
        return 1.0

    if conf.USE_ML_MODEL:
        pred_proba, pred_odds, is_good_bet = ml_predict.predict(line, alert)
        if not is_good_bet:
            ml_logger.info(f"Bad Bet. Predicted odds {pred_odds} vs {line.last_odds}")
            return 1.0


    ev = odds.compute_ev_profit(int(line.last_odds), int(alert.no_vig_price))
    amount = BET_MULT_BY_SPORT_ID.get(alert.sport_id, 1.0) * DEFAULT_BET_AMOUNT

    if line.event.sport_id == 1 and (line.market == Market.SPREAD or line.market == Market.MONEYLINE):
        # Soccer spreads/MoneyLines have sucked
        amount = amount * 0.10

    if line.event.league not in GOOD_LEAGUES:
        amount *= GOOD_LEAGUE_MULTIPLIER

    # Add multiplier based on limit. Higher limits mean more certainty
    if alert is not None and alert.bet_limit is not None and alert.bet_limit > 0:
        # Filter out low lift/limits
        # Keep bet at $1 to collect data on outcomes.
        if alert.bet_limit < 499:
            return 0.0
        if MIN_BET_LIMIT_BY_BOOK.get(line.book_id, 0) > alert.bet_limit:
            return 0.0
        if alert.bet_limit <= 750 and ev < 0.05:
            return 1.0
        elif alert.bet_limit <= 1000 and ev < 0.029:
            return 1.0
        elif alert.bet_limit <= 1250 and ev < 0.025:
            return 1.0
        elif alert.bet_limit < 2000 and ev < 0.015:
            return 1.0
        elif alert.bet_limit <= 3500 and ev < 0.01:
            return 1.0

        if alert.bet_limit >= 10000:
            amount *= 9.2
        elif alert.bet_limit >= 5000:
            amount *= 5.5
        elif alert.bet_limit >= 3000:
            amount *= 3.3
        elif alert.bet_limit > 2500:
            amount *= 2.2
        elif alert.bet_limit >= 2000:
            amount *= 1.1
        elif alert.bet_limit <= 500:
            amount *= 0.05
        elif alert.bet_limit <= 850:
            amount *= 0.15
        elif alert.bet_limit <= 1250:
            amount *= 0.55
        elif alert.bet_limit <= 1500:
            amount *= 0.75

    # Add multiplier based on odds
    if line.last_odds >= 400:
        amount *= 0.1
    elif line.last_odds >= 350:
        amount *= 0.2
    elif line.last_odds >= 300:
        amount *= 0.3
    elif line.last_odds >= 250:
        amount *= 0.55
    elif line.last_odds >= 200:
        amount *= 0.75
    elif line.last_odds >= 150:
        amount *= 0.9
    elif line.last_odds <= -150:
        amount *= 1.4
    elif line.last_odds <= -110:
        amount *= 1.2

    # Add multiplier based on EV
    if ev > 0.20:
        # Probably too good to be true
        amount *= 0.02
    elif ev > 0.08:
        amount *= 1.3
    elif ev > 0.06:
        amount *= 1.2
    elif ev > 0.04:
        amount *= 1.15
    elif ev <= 0.01:
        amount *= 0.35
    elif ev <= 0.02:
        amount *= 0.66
    elif ev < 0.025:
        amount *= 0.70

    book_mult = BOOK_MULTIPLIER.get(line.book_id, 1.0)
    amount *= book_mult

    return round(amount, 2)
