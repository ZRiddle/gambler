import json
from src import leagues
import os

# Pod run config
RE_SCRAPE_MINUTES = os.environ.get('RE_SCRAPE_MINUTES',60)  # Re-scrape lines every X minutes
RE_AUTH_MINUTES = os.environ.get('RE_AUTH_MINUTES',4.5)  # Refresh auths every X minutes
RE_SYNC_MINUTES = os.environ.get('RE_SYNC_MINUTES',12)  # Sync Txns every X minutes
CLI_PRINT_MINUTES = os.environ.get('CLI_PRINT_MINUTES',2)  # Print CLI every X minutes if no new alerts
CHECK_ALERT_SECONDS = os.environ.get('CHECK_ALERT_SECONDS',3)   # Check for new alerts every X seconds
MIN_EVENT_MATCH_SCORE = os.environ.get('MIN_EVENT_MATCH_SCORE',3.2)   # Min score for an alert to be considered a match
MIN_PROFIT_PERCENT = os.environ.get('MIN_PROFIT_PERCENT',0.0085)   # Min profit percent to place a bet
USE_ML_MODEL = os.environ.get('USE_ML_MODEL',True)   # Use the ML model to predict outcomes

GLOBAL_MAX_BET = os.environ.get('GLOBAL_MAX_BET',75)  # Max bet for BetOnline and SportsBetting
BETONLINE_MAX_BET = os.environ.get('BETONLINE_MAX_BET',75)  # Max bet for BetOnline and SportsBetting

# Scraping
MAX_EVENT_START_OFFSET_HOURS = os.environ.get('MAX_EVENT_START_OFFSET_HOURS',72)  # Max hours in the future to scrape events
CACHE_TTL = os.environ.get('CACHE_TTL',20)  # Refresh cache every X seconds
CACHE_TTL_SHORT = os.environ.get('CACHE_TTL_SHORT',10)  # Refresh cache every X seconds
CACHE_MAX_SIZE = os.environ.get('CACHE_MAX_SIZE',1024)  # Max cache size

# Min bet limit for Pinnacle lines
# Pinnacle alerts come with bet limits, higher limits mean more certainty
MIN_PINNACLE_LIMIT = {
    leagues.Sport.SOCCER: os.environ.get('MIN_BET_LIMIT_SOCCER',1000),
    leagues.Sport.TENNIS: os.environ.get('MIN_BET_LIMIT_TENNIS',1000),
    leagues.Sport.BASKETBALL: os.environ.get('MIN_BET_LIMIT_BASKETBALL',750),
    leagues.Sport.HOCKEY: os.environ.get('MIN_BET_LIMIT_HOCKEY',750),
    leagues.Sport.VOLLEYBALL: os.environ.get('MIN_BET_LIMIT_VOLLEYBALL',750),
    leagues.Sport.HANDBALL: os.environ.get('MIN_BET_LIMIT_HANDBALL',300),
    leagues.Sport.FOOTBALL: os.environ.get('MIN_BET_LIMIT_FOOTBALL',750),
    leagues.Sport.MMA: os.environ.get('MIN_BET_LIMIT_MMA',750),
    leagues.Sport.BASEBALL: os.environ.get('MIN_BET_LIMIT_BASEBALL',750)
}

PROXY_IS_ACTIVE = os.environ.get('PROXY_IS_ACTIVE',False)
ALLOW_PARTIAL_VALUE_MATCH = os.environ.get('ALLOW_PARTIAL_VALUE_MATCH',False)
PRINT_ALL_LINES = os.environ.get('PRINT_ALL_LINES',False)
PRINT_ALL_EVENTS = os.environ.get('PRINT_ALL_EVENTS',False)


class Bovada:
    ACCOUNT_ID = 4
    IS_ACTIVE = os.environ.get('BOVADA_IS_ACTIVE',False)
    IS_BETTING_ACTIVE = os.environ.get('BOVADA_IS_BETTING_ACTIVE',False)
    USE_PROXY = os.environ.get('BOVADA_USE_PROXY',True)
    FETCH_BY_LEAGUE = os.environ.get('BOVADA_FETCH_BY_LEAGUE',False)
    # Multiple bets in a short window gets Bovada accounts banned
    BET_TIMEOUT = 20  # Seconds between bets
    MAX_BET = os.environ.get('BOVADA_MAX_BET',GLOBAL_MAX_BET)


class BetOnline:
    IS_ACTIVE = os.environ.get('BETONLINE_IS_ACTIVE',True)
    IS_BETTING_ACTIVE = os.environ.get('BETONLINE_IS_BETTING_ACTIVE',True)
    USE_PROXY = os.environ.get('BETONLINE_USE_PROXY',False)
    USE_FREE_PLAY = os.environ.get('BETONLINE_USE_FREE_PLAY',False)
    MAX_BET = os.environ.get('BETONLINE_MAX_BET',GLOBAL_MAX_BET)


class SBetting:
    IS_ACTIVE = os.environ.get('SBETTING_IS_ACTIVE',True)
    IS_BETTING_ACTIVE = os.environ.get('SBETTING_IS_BETTING_ACTIVE',True)
    USE_PROXY = os.environ.get('SBETTING_USE_PROXY',False)
    USE_FREE_PLAY = os.environ.get('SBETTING_USE_FREE_PLAY',False)
    MAX_BET = os.environ.get('SBETTING_MAX_BET',GLOBAL_MAX_BET)


class BetWhale:
    IS_ACTIVE = os.environ.get('BETWHALE_IS_ACTIVE',False)
    IS_BETTING_ACTIVE = os.environ.get('BETWHALE_IS_BETTING_ACTIVE',True)
    USE_PROXY = os.environ.get('BETWHALE_USE_PROXY',True)
    FRAC_MAX = 1.0
    MAX_BET = os.environ.get('BETWHALE_MAX_BET',GLOBAL_MAX_BET)


class EveryGame:
    IS_ACTIVE = os.environ.get('EVERYGAME_IS_ACTIVE',False)
    IS_BETTING_ACTIVE = os.environ.get('EVERYGAME_IS_BETTING_ACTIVE',True)
    USE_PROXY = os.environ.get('EVERYGAME_USE_PROXY',True)
    MAX_BET = os.environ.get('EVERYGAME_MAX_BET',GLOBAL_MAX_BET)


class Nitro:
    IS_ACTIVE = os.environ.get('NITRO_IS_ACTIVE',False)
    IS_BETTING_ACTIVE = os.environ.get('NITRO_IS_BETTING_ACTIVE',True)  
    USE_PROXY = os.environ.get('NITRO_USE_PROXY',True)
    MAX_BET = os.environ.get('NITRO_MAX_BET',GLOBAL_MAX_BET)


# --------- Not Implemented ---------
class BetUS:
    IS_ACTIVE = os.environ.get('BETUS_IS_ACTIVE',False)
    IS_BETTING_ACTIVE = os.environ.get('BETUS_IS_BETTING_ACTIVE',False)
    USE_PROXY = os.environ.get('BETUS_USE_PROXY',False)
    MAX_BET = os.environ.get('BETUS_MAX_BET',GLOBAL_MAX_BET)


class BetNow:
    IS_ACTIVE = os.environ.get('BETNOW_IS_ACTIVE',False)
    IS_BETTING_ACTIVE = os.environ.get('BETNOW_IS_BETTING_ACTIVE',False)
    USE_PROXY = os.environ.get('BETNOW_USE_PROXY',False)
    MAX_BET = os.environ.get('BETNOW_MAX_BET',GLOBAL_MAX_BET)


# Deposit/Withdraw info for stats
with open("payments.json", "r") as f:
    payment_data = json.load(f)
    BOOK_DEPOSITS = payment_data["BOOK_DEPOSITS"]
    BOOK_WITHDRAWS = payment_data["BOOK_WITHDRAWS"]
