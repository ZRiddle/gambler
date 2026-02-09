"""Module to compute bet amount."""
from src import global_config as conf
from src.const import Market
from src.db import Line, PodAlert
from src.leagues import Sport
from src.ml import predict as ml_predict
from src.ml.core import logger as ml_logger
from src.utils import odds
from src.utils.config import Config
from src.bet_amount_optimizer import get_optimizer, KellyBet

config = Config("../config.toml").get_config()
bet_config = config.get("bet_config", {})
books = config.get("books", {})
sports = config.get("sports", {})

DEFAULT_BET_AMOUNT = bet_config.get("default_bet_amount", 1.0)
GOOD_LEAGUE_MULTIPLIER = bet_config.get("good_league_multiplier", 1.3)
BET_MULT_BY_SPORT_ID = {
    1: sports['soccer'].get('multiplier', 1.0),
    2: sports['tennis'].get('multiplier', 1.0),
    3: sports['basketball'].get('multiplier', 1.0),
    4: sports['hockey'].get('multiplier', 1.0),
    5: sports['volleyball'].get('multiplier', 1.0),
    6: sports['handball'].get('multiplier', 1.0),
    7: sports['football'].get('multiplier', 1.0),
    8: sports['mma'].get('multiplier', 1.0),
    9: sports['baseball'].get('multiplier', 1.0),
}

BOOK_MULTIPLIER = {
    1: books['bovada'].get('multiplier', 1.0),
    3: books['betonline'].get('multiplier', 1.0),
    4: books['everygame'].get('multiplier', 1.0),
    5: books['nitro'].get('multiplier', 1.0),
    6: books['betwhale'].get('multiplier', 1.0),
    7: books['betonline'].get('multiplier', 1.0),
}

MIN_BET_LIMIT_BY_BOOK = {
    1: books['bovada'].get('bet_limit', 999),
    3: books['betonline'].get('bet_limit', 999),
    4: books['everygame'].get('bet_limit', 999),
    5: books['nitro'].get('bet_limit', 999),
    6: books['betwhale'].get('bet_limit', 999),
    7: books['betonline'].get('bet_limit', 999),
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
    """Get bet amount using Kelly Criterion if enabled, otherwise legacy logic."""
    # Check if we should use Kelly sizing
    use_kelly = bet_config.get("use_kelly_sizing", True)  # Default to True
    
    # Get ML prediction if enabled
    pred_proba = None
    if conf.USE_ML_MODEL:
        pred_proba, pred_odds, is_good_bet = ml_predict.predict(line, alert)
        if not is_good_bet:
            ml_logger.info(f"Bad Bet. Predicted odds {pred_odds} vs {line.last_odds}")
            return 0.0  # Changed from 1.0 to 0.0 - don't bet on bad predictions
    
    # Use Kelly sizing if enabled and we have a prediction
    if use_kelly and pred_proba is not None:
        optimizer = get_optimizer()
        bet_amount, kelly_result = optimizer.get_bet_size_for_alert(
            line=line,
            alert=alert,
            model_prob=pred_proba,
            model_confidence=0.9  # Can adjust based on model performance
        )
        
        if kelly_result.has_edge:
            ml_logger.info(
                f"Kelly bet: ${bet_amount} | Edge: {kelly_result.edge:.2%} | "
                f"Win prob: {kelly_result.win_probability:.2%} | "
                f"Kelly fraction: {kelly_result.kelly_fraction:.3f}"
            )
            return float(bet_amount)
        else:
            ml_logger.info(f"No edge detected by Kelly. Edge: {kelly_result.edge:.2%}")
            return 0.0
    
    # Fall back to legacy logic if Kelly disabled or no ML prediction
    ml_logger.info("Using legacy bet sizing logic")

    ev = odds.compute_ev_profit(int(line.last_odds), int(alert.no_vig_price))
    amount = BET_MULT_BY_SPORT_ID.get(alert.sport_id, 1.0) * DEFAULT_BET_AMOUNT

    if line.event.league not in GOOD_LEAGUES:
        amount *= GOOD_LEAGUE_MULTIPLIER

    if line.event.sport_id == 1 and (line.market == Market.SPREAD or "Corner" in line.market):
        # Soccer spreads are tricky
        amount = amount * 0.4

    # Add multiplier based on limit. Higher limits mean more certainty
    if alert is not None and alert.bet_limit is not None and alert.bet_limit > 0:
        if alert.bet_limit < 499:
            return 0.0
        if MIN_BET_LIMIT_BY_BOOK.get(line.book_id, 0) > alert.bet_limit:
            # ml_logger.info(yellow("Bet limit too low"))
            return 0.0

        # Keep bet at $1 to collect data on outcomes.
        sport_limit = conf.MIN_PINNACLE_LIMIT.get(Sport.from_id(line.event.sport_id), [2000, 2000])[1]
        if alert.bet_limit < sport_limit:
            return 1.0

        if line.last_odds > 550:
            # risky business
            return 1.0

        # Filter out low lift/limits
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

        if alert.bet_limit > 20000:
            amount *= 9.2
        if alert.bet_limit >= 10000:
            amount *= 8.0
        elif alert.bet_limit >= 5000:
            amount *= 5.5
        elif alert.bet_limit >= 3000:
            amount *= 3.5
        elif alert.bet_limit > 2500:
            amount *= 2.2
        elif alert.bet_limit >= 2000:
            amount *= 1.5
        elif alert.bet_limit <= 500:
            amount *= 0.05
        elif alert.bet_limit <= 850:
            amount *= 0.15
        elif alert.bet_limit <= 1250:
            amount *= 0.55
        elif alert.bet_limit <= 1500:
            amount *= 0.75

    # Add multiplier based on odds
    if line.last_odds >= 450:
        amount *= 0.1
    elif line.last_odds >= 400:
        amount *= 0.2
    elif line.last_odds >= 350:
        amount *= 0.25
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
