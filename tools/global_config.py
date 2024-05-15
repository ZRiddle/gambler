import json
from utils.load_config import config
from utils.path import get_payments_path
from tools import leagues

# pod_config config
CLI_PRINT_MINUTES = config['pod_config'].get('cli_print_minutes', 2)
CHECK_ALERT_SECONDS = config['pod_config'].get('check_alert_seconds', 3)
MIN_EVENT_MATCH_SCORE = config['pod_config'].get('min_event_match_score', 3.2)
MIN_PROFIT_PERCENT = config['pod_config'].get('min_profit_percent', 0.0085)
PAYMENTS_FILE = config['books'].get('payments_path', '/data/payments.json')

RE_SCRAPE_MINUTES = config['pod_config'].get('re_scrape_minutes', 53)
RE_AUTH_MINUTES = config['pod_config'].get('re_auth_minutes', 4.5)
RE_SYNC_MINUTES = config['pod_config'].get('re_sync_minutes', 12)
USE_ML_MODEL = config['pod_config'].get('use_ml_model', False)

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
    leagues.Sport.SOCCER:     config['sports']['soccer'].get('min_bet_limit', 1000),
    leagues.Sport.TENNIS:     config['sports']['tennis'].get('min_bet_limit', 1000),
    leagues.Sport.BASKETBALL: config['sports']['basketball'].get('min_bet_limit', 750),
    leagues.Sport.HOCKEY:     config['sports']['hockey'].get('min_bet_limit', 750),
    leagues.Sport.VOLLEYBALL: config['sports']['volleyball'].get('min_bet_limit', 750),
    leagues.Sport.HANDBALL:   config['sports']['handball'].get('min_bet_limit', 300),
    leagues.Sport.FOOTBALL:   config['sports']['football'].get('min_bet_limit', 750),
    leagues.Sport.MMA:        config['sports']['mma'].get('min_bet_limit', 750),
    leagues.Sport.BASEBALL:   config['sports']['baseball'].get('min_bet_limit', 750),
}

PROXY_IS_ACTIVE = config['proxy'].get('is_active', False)
ALLOW_PARTIAL_VALUE_MATCH = config['debug'].get('allow_partial_value_match', False)
PRINT_ALL_LINES = config['debug'].get('print_all_lines', False)
PRINT_ALL_EVENTS = config['debug'].get('print_all_events', False)


class Bovada:
    ACCOUNT_ID = 4
    SITE_NAME = config['books']['bovada'].get('site_name', 'Bovada')
    IS_ACTIVE = config['books']['bovada'].get('is_active', False)
    IS_BETTING_ACTIVE = config['books']['bovada'].get('is_betting_active', False)
    USE_PROXY = config['books']['bovada'].get('use_proxy', False)
    FETCH_BY_LEAGUE = config['books']['bovada'].get('fetch_by_league', False)
    BET_TIMEOUT = config['books']['bovada'].get('bet_timeout', 20)
    MAX_BET = config['books']['bovada'].get('max_bet', GLOBAL_MAX_BET)


class BetOnline:
    SITE_NAME = config['books']['betonline'].get('site_name', 'BetOnline')
    IS_ACTIVE = config['books']['betonline'].get('is_active', False)
    IS_BETTING_ACTIVE = config['books']['betonline'].get('is_betting_active', False)
    USE_PROXY = config['books']['betonline'].get('use_proxy', False)
    USE_FREE_PLAY = config['books']['betonline'].get('use_free_play', False)
    MAX_BET = config['books']['betonline'].get('max_bet', GLOBAL_MAX_BET)


class SBetting:
    SITE_NAME = config['books']['sbetting'].get('site_name', 'SportsBetting')
    IS_ACTIVE = config['books']['sbetting'].get('is_active', False)
    IS_BETTING_ACTIVE = config['books']['sbetting'].get('is_betting_active', False)
    USE_PROXY = config['books']['sbetting'].get('use_proxy', False)
    USE_FREE_PLAY = config['books']['sbetting'].get('use_free_play', False)
    MAX_BET = config['books']['sbetting'].get('max_bet', GLOBAL_MAX_BET)


class BetWhale:
    SITE_NAME = config['books']['betwhale'].get('site_name', 'BetWhale')
    IS_ACTIVE = config['books']['betwhale'].get('is_active', False)
    IS_BETTING_ACTIVE = config['books']['betwhale'].get('is_betting_active', False)
    USE_PROXY = config['books']['betwhale'].get('use_proxy', False)
    FRAC_MAX = config['books']['betwhale'].get('frac_max', 1.0)
    MAX_BET = config['books']['betwhale'].get('max_bet', GLOBAL_MAX_BET)


class EveryGame:
    SITE_NAME = config['books']['everygame'].get('site_name', 'EveryGame')
    IS_ACTIVE = config['books']['everygame'].get('is_active', False)
    IS_BETTING_ACTIVE = config['books']['everygame'].get('is_betting_active', False)
    USE_PROXY = config['books']['everygame'].get('use_proxy', False)
    MAX_BET = config['books']['everygame'].get('max_bet', GLOBAL_MAX_BET)


class Nitro:
    SITE_NAME = config['books']['nitro'].get('site_name', 'Nitrogen')
    IS_ACTIVE = config['books']['nitro'].get('is_active', False)
    IS_BETTING_ACTIVE = config['books']['nitro'].get('is_betting_active', False)
    USE_PROXY = config['books']['nitro'].get('use_proxy', False)
    MAX_BET = config['books']['nitro'].get('max_bet', GLOBAL_MAX_BET)


# --------- Not Implemented ---------
class BetUS:
    SITE_NAME = config['books']['betus'].get('site_name', 'BetUS')
    IS_ACTIVE = config['books']['betus'].get('is_active', False)
    IS_BETTING_ACTIVE = config['books']['betus'].get('is_betting_active', False)
    USE_PROXY = config['books']['betus'].get('use_proxy', False)
    MAX_BET = config['books']['betus'].get('max_bet', GLOBAL_MAX_BET)


class BetNow:
    SITE_NAME = config['books']['betnow'].get('site_name', 'BetNow')
    IS_ACTIVE = config['books']['betnow'].get('is_active', False)
    IS_BETTING_ACTIVE = config['books']['betnow'].get('is_betting_active', False)
    USE_PROXY = config['books']['betnow'].get('use_proxy', False)
    MAX_BET = config['books']['betnow'].get('max_bet', GLOBAL_MAX_BET)


# Deposit/Withdraw info for stats
with open(get_payments_path(), "r") as f:
    payment_data = json.load(f)
    BOOK_DEPOSITS = payment_data["BOOK_DEPOSITS"]
    BOOK_WITHDRAWS = payment_data["BOOK_WITHDRAWS"]
