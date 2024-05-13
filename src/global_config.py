import json
from utils.config import Config
from tools import leagues

config = Config("config.toml").get_config()
# Pod run config
RE_SCRAPE_MINUTES = 60  # Re-scrape lines every X minutes
RE_AUTH_MINUTES = 4.5  # Refresh auths every X minutes
RE_SYNC_MINUTES = 12  # Sync Txns every X minutes
CLI_PRINT_MINUTES = 2  # Print CLI every X minutes if no new alerts
CHECK_ALERT_SECONDS = 3  # Check for new alerts every X seconds
MIN_EVENT_MATCH_SCORE = 3.2  # Min score for an alert to be considered a match
MIN_PROFIT_PERCENT = 0.0085  # Min profit percent to place a bet
USE_ML_MODEL = False  # Use the ML model to predict outcomes


accounts = config.get("account_config", {})
bets = config.get("bet_config", {})
books = config.get("books", {})
debug = config.get("debug", {})
pod = config.get("pod", {})
scrape = config.get("scrape_config", {})
sports = config.get("sports", {})

# Pod config
CLI_PRINT_MINUTES = pod.get('cli_print_minutes', 2)
CHECK_ALERT_SECONDS = pod.get('check_alert_seconds', 3)
MIN_EVENT_MATCH_SCORE = pod.get('min_event_match_score', 3.2)
MIN_PROFIT_PERCENT = pod.get('min_profit_percent', 0.0085)
PAYMENTS_FILE = books.get('payments_path', '../data/payments.json')

RE_SCRAPE_MINUTES = pod.get('re_scrape_minutes', 53)
RE_AUTH_MINUTES = pod.get('re_auth_minutes', 4.5)
RE_SYNC_MINUTES = pod.get('re_sync_minutes', 12)
USE_ML_MODEL = pod.get('use_ml_model', False)

# Betting config
GLOBAL_MAX_BET = config['bet_config'].get('global_max_bet', 64)
GLOBAL_MIN_BET = config['bet_config'].get('global_min_bet', 12)

# Scraping
MAX_EVENT_START_OFFSET_HOURS = config['scrape_config'].get('max_event_start_offset_hours', 72)
CACHE_TTL = config['scrape_config'].get('cache_ttl', 20)
CACHE_TTL_SHORT = config['scrape_config'].get('cache_ttl_short', 10)
CACHE_MAX_SIZE = config['scrape_config'].get('cache_max_size', 1024)

# Min bet limit for Pinnacle lines
# Pinnacle alerts come with bet limits, higher limits mean more certainty
MIN_PINNACLE_LIMIT = {
    leagues.Sport.SOCCER:     sports['soccer'].get('min_bet_limit', 1000),
    leagues.Sport.TENNIS:     sports['tennis'].get('min_bet_limit', 1000),
    leagues.Sport.BASKETBALL: sports['basketball'].get('min_bet_limit', 750),
    leagues.Sport.HOCKEY:     sports['hockey'].get('min_bet_limit', 750),
    leagues.Sport.VOLLEYBALL: sports['volleyball'].get('min_bet_limit', 750),
    leagues.Sport.HANDBALL:   sports['handball'].get('min_bet_limit', 300),
    leagues.Sport.FOOTBALL:   sports['football'].get('min_bet_limit', 750),
    leagues.Sport.MMA:        sports['mma'].get('min_bet_limit', 750),
    leagues.Sport.BASEBALL:   sports['baseball'].get('min_bet_limit', 750),
}

PROXY_IS_ACTIVE = config['account_config'].get('is_active', False)
ALLOW_PARTIAL_VALUE_MATCH = config['debug'].get('allow_partial_value_match', False)
PRINT_ALL_LINES = config['debug'].get('print_all_lines', False)
PRINT_ALL_EVENTS = config['debug'].get('print_all_events', False)


class Bovada:
    ACCOUNT_ID = 4
    SITE_NAME = books['bovada'].get('site_name', 'Bovada')
    IS_ACTIVE = books['bovada'].get('is_active', False)
    IS_BETTING_ACTIVE = books['bovada'].get('is_betting_active', False)
    USE_PROXY = books['bovada'].get('use_proxy', False)
    FETCH_BY_LEAGUE = books['bovada'].get('fetch_by_league', False)
    BET_TIMEOUT = books['bovada'].get('bet_timeout', 20)
    MAX_BET = books['bovada'].get('max_bet', GLOBAL_MAX_BET)

class BetOnline:
    SITE_NAME = books['betonline'].get('site_name', 'BetOnline')
    IS_ACTIVE = books['betonline'].get('is_active', False)
    IS_BETTING_ACTIVE = books['betonline'].get('is_betting_active', False)
    USE_PROXY = books['betonline'].get('use_proxy', False)
    USE_FREE_PLAY = books['betonline'].get('use_free_play', False)
    MAX_BET = books['betonline'].get('max_bet', GLOBAL_MAX_BET)


class SBetting:
    SITE_NAME = books['sbetting'].get('site_name', 'SportsBetting')
    IS_ACTIVE = books['sbetting'].get('is_active', False)
    IS_BETTING_ACTIVE = books['sbetting'].get('is_betting_active', False)
    USE_PROXY = books['sbetting'].get('use_proxy', False)
    USE_FREE_PLAY = books['sbetting'].get('use_free_play', False)
    MAX_BET = books['sbetting'].get('max_bet', GLOBAL_MAX_BET)


class BetWhale:
    SITE_NAME = books['betwhale'].get('site_name', 'BetWhale')
    IS_ACTIVE = books['betwhale'].get('is_active', False)
    IS_BETTING_ACTIVE = books['betwhale'].get('is_betting_active', False)
    USE_PROXY = books['betwhale'].get('use_proxy', False)
    FRAC_MAX = books['betwhale'].get('frac_max', 1.0)
    MAX_BET = books['betwhale'].get('max_bet', GLOBAL_MAX_BET)


class EveryGame:
    SITE_NAME = books['everygame'].get('site_name', 'EveryGame')
    IS_ACTIVE = books['everygame'].get('is_active', False)
    IS_BETTING_ACTIVE = books['everygame'].get('is_betting_active', False)
    USE_PROXY = books['everygame'].get('use_proxy', False)
    MAX_BET = books['everygame'].get('max_bet', GLOBAL_MAX_BET)


class Nitro:
    SITE_NAME = books['nitro'].get('site_name', 'Nitrogen')
    IS_ACTIVE = books['nitro'].get('is_active', False)
    IS_BETTING_ACTIVE = books['nitro'].get('is_betting_active', False)
    USE_PROXY = books['nitro'].get('use_proxy', False)
    MAX_BET = books['nitro'].get('max_bet', GLOBAL_MAX_BET)


# --------- Not Implemented ---------
class BetUS:
    SITE_NAME = books['betus'].get('site_name', 'BetUS')
    IS_ACTIVE = books['betus'].get('is_active', False)
    IS_BETTING_ACTIVE = books['betus'].get('is_betting_active', False)
    USE_PROXY = books['betus'].get('use_proxy', False)
    MAX_BET = books['betus'].get('max_bet', GLOBAL_MAX_BET)


class BetNow:
    SITE_NAME = books['betnow'].get('site_name', 'BetNow')
    IS_ACTIVE = books['betnow'].get('is_active', False)
    IS_BETTING_ACTIVE = books['betnow'].get('is_betting_active', False)
    USE_PROXY = books['betnow'].get('use_proxy', False)
    MAX_BET = books['betnow'].get('max_bet', GLOBAL_MAX_BET)


# Deposit/Withdraw info for stats
with open('data/payments.json', "r") as f:
    payment_data = json.load(f)
    BOOK_DEPOSITS = payment_data["BOOK_DEPOSITS"]
    BOOK_WITHDRAWS = payment_data["BOOK_WITHDRAWS"]
