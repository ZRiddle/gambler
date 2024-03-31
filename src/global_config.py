
# Pod run config
RE_SCRAPE_MINUTES = 60  # Re-scrape lines every X minutes
RE_AUTH_MINUTES = 12  # Re-check authentications every X minutes
CLI_PRINT_MINUTES = 2  # Print CLI every X minutes if no new alerts
CHECK_ALERT_SECONDS = 3  # Check for new alerts every X seconds
MIN_EVENT_MATCH_SCORE = 3.0  # Min score for an alert to be considered a match
MIN_PROFIT_PERCENT = 0.0051  # Min profit percent to place a bet

# Scraping
MAX_EVENT_START_OFFSET_HOURS = 72  # Max hours in the future to scrape events
CACHE_TTL = 60 * 3  # 3 minutes
CACHE_MAX_SIZE = 1024  # Max size of the cache

ALLOW_PARTIAL_VALUE_MATCH = False

PRINT_ALL_LINES = False
PRINT_ALL_EVENTS = False

GLOBAL_MAX_BET = 500  # Max bet amount

class Bovada:
    IS_BETTING_ACTIVE = True
    USE_PROXY = False
    FETCH_BY_LEAGUE = False

class BetNow:
    IS_BETTING_ACTIVE = False
    USE_PROXY = False

class BetOnline:
    IS_BETTING_ACTIVE = True
    USE_PROXY = False
    USE_FREE_PLAY = False

class BetWhale:
    IS_BETTING_ACTIVE = True
    USE_PROXY = False
    FRAC_MAX = 1.0

class EveryGame:
    IS_BETTING_ACTIVE = True
    USE_PROXY = False

class Nitro:
    IS_BETTING_ACTIVE = False
    USE_PROXY = False

class SBetting:
    IS_BETTING_ACTIVE = True
    USE_PROXY = False
    USE_FREE_PLAY = False


INITIAL_DEPOSIT = 7423.0

BOOK_BASE_DEPOSITS = {
    "bovada": 3300,
    "betonline": 1950.20,
    "betus": 1,
    "everygame": 6507,
    "nitro": 1,
    "betwhale": 1000.53,
    "sbetting": 1008,

}

# Newest first
BOOK_DEPOSITS = {
    "bovada": [
        508.67,
        501.95,
        411.87,
        236.06,
        145.05,
        310.03,
        50.81,
        1543.59,
    ],
    "betonline": [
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
        1500,  # 3/29/24 LTC
        437.1,  # 3/27/24 LTC
        1000.53,  # 3/17/24 LTC
    ],
    "sbetting": [
        497.0,  # 3/30/24 LTC
        1008.0,  # 3/24/24 ETH
    ],
    "betnow": [],
}

# Newest first
BOOK_WITHDRAWS = {
    "bovada": [3000, 1000, 1500, 1000.0],
    "betus": [],
    "betonline": [1500.0, 2000.0],
    "everygame": [],
    "nitro": [],
    "betwhale": [],
    "sbetting": [],
}
