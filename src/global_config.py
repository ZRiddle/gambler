from src import leagues

# Pod run config
RE_SCRAPE_MINUTES = 60  # Re-scrape lines every X minutes
RE_AUTH_MINUTES = 4.5  # Refresh auths every X minutes
RE_SYNC_MINUTES = 12  # Sync Txns every X minutes
CLI_PRINT_MINUTES = 2  # Print CLI every X minutes if no new alerts
CHECK_ALERT_SECONDS = 3  # Check for new alerts every X seconds
MIN_EVENT_MATCH_SCORE = 3.2  # Min score for an alert to be considered a match
MIN_PROFIT_PERCENT = 0.0085  # Min profit percent to place a bet

GLOBAL_MAX_BET = 555  # Max bet amount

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
    ACCOUNT_ID = 3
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
    MAX_BET = 800

class SBetting:
    IS_ACTIVE = True
    IS_BETTING_ACTIVE = True
    USE_PROXY = False
    USE_FREE_PLAY = False
    MAX_BET = 700

class BetWhale:
    IS_ACTIVE = True
    IS_BETTING_ACTIVE = True
    USE_PROXY = True
    FRAC_MAX = 1.0
    MAX_BET = 450

class EveryGame:
    IS_ACTIVE = True
    IS_BETTING_ACTIVE = True
    USE_PROXY = True
    MAX_BET = GLOBAL_MAX_BET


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

class Nitro:
    IS_ACTIVE = False
    IS_BETTING_ACTIVE = False
    USE_PROXY = False
    MAX_BET = GLOBAL_MAX_BET


# Deposit/Withdraw info for stats
# INITIAL_DEPOSIT = 7423.0

# BOOK_BASE_DEPOSITS = {
#     "bovada-0": 3300,
#     "bovada-1": 875,
#     "bovada-2": 647,
#     "bovada-3": 1000,
#     "betonline": 1950.20,
#     "betus": 1,
#     "everygame": 6507,
#     "nitro": 1,
#     "betwhale": 2000.53,
#     "sbetting": 2008,
# }

# Newest first
BOOK_DEPOSITS = {
    "bovada-0": [
        1002.0, # 4/1/24 LTC w/ $500 bonus
        508.67,
        501.95,
        411.87,
        236.06,
        145.05,
        310.03,
        50.81,
        1543.59,
    ],
    "bovada-1": [
        #1000,  # 4/15/24 ETH-Desktop
        100,  # 4/17/24 ETH-Tax2
        775,  # 4/17/24 ETH-Tax2
        191.6,  # 4/17/24 ETH-Tax2
    ],
    "bovada-2": [
        977.0,  # 4/27/24 ETH-Fox-Deployer
        647.5,  # 4/27/24 ETH-Fox-Deployer
    ],
    "bovada-3": [
        1002.63,  # 4/30/24 ETH-Fox-Dev
        1000.20,  # 5/01/24 ETH-Fox-Dev
    ],
    "betonline": [
        5019.0,  # 4/23/24 ETH-Desktop
        1000.0,  # 4/9/24 LTC
        200.04,
        252.22,
        499,
        1001.80,
    ],
    "betus": [],
    "everygame": [
        1001.38,
        2000.63,
        1805.39,
        614.73,
        597.52,
        1239.03 - 375,
        148.01,
    ],
    "nitro": [],
    "betwhale": [
        1500,  # 3/29/24 LTC w/ $1500 bonus
        437.1,  # 3/27/24 LTC
        1000.53,  # 3/17/24 LTC w/ $1250 bonus
    ],
    "sbetting": [
        1001.0,  # 4/24/24 ETH-Tax-2
        4861.0,  # 4/24/24 ETH-Desktop
        1005.0,  # 4/22/24 ETH-Desktop
        1002.0,  # 4/20/24 ETH-Desktop
        100.0,   # 4/18/24 LTC
        1000.0,  # 4/09/24 LTC
        497.0,   # 3/30/24 LTC
        1008.0,  # 3/24/24 ETH
    ],
    "betnow": [],
}

# Newest first
BOOK_WITHDRAWS = {
    "bovada-0": [
        130, 400, 4000, 3000, 1000, 1500, 1000.0,
    ],
    "bovada-1": [1300, 1200],
    "bovada-2": [681.15],
    "bovada-3": [],
    "betus": [],
    "betonline": [
        3000, 2000, 4000, 1500.0, 2000.0,
    ],
    "everygame": [
        532, 1000, 2500, 3000,
    ],
    "nitro": [],
    "betwhale": [
        2500, 500, 500, 750, 1111,
    ],
    "sbetting": [
        3000, 2010,
    ],
}
