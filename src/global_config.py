import json
from src import leagues

# Pod run config
RE_SCRAPE_MINUTES = 60  # Re-scrape lines every X minutes
RE_AUTH_MINUTES = 4.5  # Refresh auths every X minutes
RE_SYNC_MINUTES = 12  # Sync Txns every X minutes
CLI_PRINT_MINUTES = 2  # Print CLI every X minutes if no new alerts
CHECK_ALERT_SECONDS = 3  # Check for new alerts every X seconds
MIN_EVENT_MATCH_SCORE = 3.2  # Min score for an alert to be considered a match
MIN_PROFIT_PERCENT = 0.0085  # Min profit percent to place a bet
USE_ML_MODEL = False  # Use the ML model to predict outcomes

GLOBAL_MAX_BET = 555  # Max bet amount
BETONLINE_MAX_BET = 850  # Max bet for BetOnline and SportsBetting

# Run async bet placement for these books
ASYNC_BET_BOOKS = ["betonline", "everygame", "sbetting", "bovada"]

# Scraping
MAX_EVENT_START_OFFSET_HOURS = 72  # Max hours in the future to scrape events
CACHE_TTL = 20  # Refresh cache every X seconds
CACHE_TTL_SHORT = 10  # Refresh cache every X seconds
CACHE_MAX_SIZE = 1024  # Max size of the cache


# Min bet limit for Pinnacle lines
# Pinnacle alerts come with bet limits, higher limits mean more certainty
MIN_PINNACLE_LIMIT = {
    leagues.Sport.SOCCER: 1000,
    leagues.Sport.TENNIS: 1000,
    leagues.Sport.BASKETBALL: 750,
    leagues.Sport.HOCKEY: 500,
    leagues.Sport.VOLLEYBALL: 500,
    leagues.Sport.HANDBALL: 300,
    leagues.Sport.FOOTBALL: 750,
    leagues.Sport.MMA: 750,
    leagues.Sport.BASEBALL: 750,
}
PROXY_IS_ACTIVE = False

ALLOW_PARTIAL_VALUE_MATCH = False
PRINT_ALL_LINES = False
PRINT_ALL_EVENTS = False


class Bovada:
    ACCOUNT_ID = 4
    IS_ACTIVE = True
    IS_BETTING_ACTIVE = True
    USE_PROXY = True
    FETCH_BY_LEAGUE = False
    # Multiple bets in a short window gets Bovada accounts banned
    BET_TIMEOUT = 20  # Seconds between bets
    MAX_BET = GLOBAL_MAX_BET

class BetOnline:
    IS_ACTIVE = True
    IS_BETTING_ACTIVE = True
    USE_PROXY = False
    USE_FREE_PLAY = False
    MAX_BET = BETONLINE_MAX_BET

class SBetting:
    IS_ACTIVE = True
    IS_BETTING_ACTIVE = True
    USE_PROXY = False
    USE_FREE_PLAY = False
    MAX_BET = BETONLINE_MAX_BET

class EveryGame:
    IS_ACTIVE = True
    IS_BETTING_ACTIVE = True
    USE_PROXY = True
    MAX_BET = GLOBAL_MAX_BET

class BetWhale:
    IS_ACTIVE = True
    IS_BETTING_ACTIVE = True
    USE_PROXY = True
    FRAC_MAX = 1.0
    MAX_BET = 300
    # If you have a rollover the min is $10,
    # otherwise $3 will work.
    MIN_BET_AMOUNT = 10.0

class Nitro:
    IS_ACTIVE = False
    IS_BETTING_ACTIVE = False
    USE_PROXY = False
    MAX_BET = 25


# --------- Not Implemented ---------
class BetUS:
    IS_ACTIVE = False
    IS_BETTING_ACTIVE = False
    USE_PROXY = False
    MAX_BET = GLOBAL_MAX_BET

class BetNow:
    IS_ACTIVE = False
    IS_BETTING_ACTIVE = False
    USE_PROXY = False
    MAX_BET = GLOBAL_MAX_BET


# Deposit/Withdraw info for stats
with open("payments.json", "r") as f:
    payment_data = json.load(f)
    BOOK_DEPOSITS = payment_data["BOOK_DEPOSITS"]
    BOOK_WITHDRAWS = payment_data["BOOK_WITHDRAWS"]
