
import os
import json

from src import leagues
from src.configs import BookConfig
from src.utils.config import Config
from src.utils.proxy import SmartProxy


current_dir = os.path.dirname(os.path.abspath(__file__))
root_dir = os.path.dirname(current_dir)
config_path = os.path.join(root_dir, 'config.toml')
config = Config(config_path).get_config()

accounts = config.get("books", {})
bets = config.get("bet_config", {})
books = config.get("books", {})
debug = config.get("debug", {})
pod = config.get("pod_config", {})
scrape = config.get("scrape_config", {})
sports = config.get("sports", {})

# Pod config
CLI_PRINT_MINUTES = pod.get('cli_print_minutes', 2)
CHECK_ALERT_SECONDS = pod.get('check_alert_seconds', 3)
MIN_EVENT_MATCH_SCORE = pod.get('min_event_match_score', 3.2)
MIN_PROFIT_PERCENT = pod.get('min_profit_percent', 0.0085)
LAST_OPENING_LINE_ID = pod.get('last_opening_line_id')
PAYMENTS_FILE = books.get('payments_path', os.path.join(root_dir, 'data/payments.json'))

RE_SCRAPE_MINUTES = pod.get('re_scrape_minutes', 53)
RE_AUTH_MINUTES = pod.get('re_auth_minutes', 4.5)
RE_SYNC_MINUTES = pod.get('re_sync_minutes', 12)

# Betting config
GLOBAL_MAX_BET = config['bet_config'].get('global_max_bet', 20)
USE_ML_MODEL = config['bet_config'].get('use_ml_model', False)

# Run async bet placement for these books
ASYNC_BET_BOOKS = config['books'].get('async_bet_books', ['everygame'])

# Scraping
MAX_EVENT_START_OFFSET_HOURS = config['scrape_config'].get('max_event_start_offset_hours', 72)
CACHE_TTL = config['scrape_config'].get('cache_ttl', 20)
CACHE_TTL_SHORT = config['scrape_config'].get('cache_ttl_short', 10)
CACHE_MAX_SIZE = config['scrape_config'].get('cache_max_size', 1024)

# Pinnacle alerts come with bet limits, higher limits mean more certainty
sport_limits = sports.get('bet_limits', {})
MIN_PINNACLE_LIMIT = {
    leagues.Sport.SOCCER: sport_limits.get('soccer', [2000, 2000]),
    leagues.Sport.TENNIS: sport_limits.get('tennis', [2000, 2000]),
    leagues.Sport.BASKETBALL: sport_limits.get('basketball', [2000, 2000]),
    leagues.Sport.HOCKEY: sport_limits.get('hockey', [2000, 2000]),
    leagues.Sport.VOLLEYBALL: sport_limits.get('volleyball', [2000, 2000]),
    leagues.Sport.HANDBALL: sport_limits.get('handball', [2000, 2000]),
    leagues.Sport.FOOTBALL: sport_limits.get('football', [2000, 2000]),
    leagues.Sport.MMA: sport_limits.get('mma', [2000, 2000]),
    leagues.Sport.BASEBALL: sport_limits.get('baseball', [2000, 2000]),
}


# Proxy
PROXY_KEEP_ALIVE_SECONDS = config['scrape_config'].get('proxy_keep_alive_seconds', 30)


ALLOW_PARTIAL_VALUE_MATCH = config['debug'].get('allow_partial_value_match', False)
PRINT_ALL_LINES = config['debug'].get('print_all_lines', False)
PRINT_ALL_EVENTS = config['debug'].get('print_all_events', False)


Bovada = BookConfig.from_dict(books['bovada'])
BetOnline = BookConfig.from_dict(books['betonline'])
SBetting = BookConfig.from_dict(books['sbetting'])
EveryGame = BookConfig.from_dict(books['everygame'])
BetWhale = BookConfig.from_dict(books['betwhale'])


# Setup BetWhale accounts
_num_betwhale_accounts = books['betwhale'].get('max_account_id', 0) + 1
BETWHALE_CONFIGS = {
    i: BookConfig.from_dict(books['betwhale'].get(f"account{i}", {}))
    for i in range(_num_betwhale_accounts)
}

# Delete empty accounts
BETWHALE_CONFIGS = {
    k: v for k, v in BETWHALE_CONFIGS.items() if (v.IS_ACTIVE and v.IS_BETTING_ACTIVE)
}


# class Bovada:
#     ACCOUNT_ID = books['bovada'].get('account_id', 0)
#     SITE_NAME = books['bovada'].get('site_name', 'Bovada')
#     IS_ACTIVE = books['bovada'].get('is_active', False)
#     IS_BETTING_ACTIVE = books['bovada'].get('is_betting_active', False)
#     USE_PROXY = books['bovada'].get('use_proxy', False)
#     USE_BET_PROXY = books['bovada'].get('use_bet_proxy', False)
#     BET_TIMEOUT = books['bovada'].get('bet_timeout', 20)
#     MAX_BET = books['bovada'].get('max_bet', GLOBAL_MAX_BET)
#     PROXY = SmartProxy.from_config(books['bovada'].get('proxy', {}))


# class BetOnline:
#     ACCOUNT_ID = books['betonline'].get('account_id', 0)
#     SITE_NAME = books['betonline'].get('site_name', 'BetOnline')
#     IS_ACTIVE = books['betonline'].get('is_active', False)
#     IS_BETTING_ACTIVE = books['betonline'].get('is_betting_active', False)
#     USE_PROXY = books['betonline'].get('use_proxy', False)
#     USE_BET_PROXY = books['betonline'].get('use_bet_proxy', False)
#     MAX_BET = books['betonline'].get('max_bet', GLOBAL_MAX_BET)
#     PROXY = SmartProxy.from_config(books['betonline'].get('proxy', {}))
#
#
# class SBetting:
#     ACCOUNT_ID = books['sbetting'].get('account_id', 0)
#     SITE_NAME = books['sbetting'].get('site_name', 'SportsBetting')
#     IS_ACTIVE = books['sbetting'].get('is_active', False)
#     IS_BETTING_ACTIVE = books['sbetting'].get('is_betting_active', False)
#     USE_PROXY = books['sbetting'].get('use_proxy', False)
#     USE_BET_PROXY = books['sbetting'].get('use_bet_proxy', False)
#     MAX_BET = books['sbetting'].get('max_bet', GLOBAL_MAX_BET)
#     PROXY = SmartProxy.from_config(books['sbetting'].get('proxy', {}))
#
#
# class EveryGame:
#     ACCOUNT_ID = books['everygame'].get('account_id', 0)
#     SITE_NAME = books['everygame'].get('site_name', 'EveryGame')
#     IS_ACTIVE = books['everygame'].get('is_active', False)
#     IS_BETTING_ACTIVE = books['everygame'].get('is_betting_active', False)
#     USE_PROXY = books['everygame'].get('use_proxy', False)
#     USE_BET_PROXY = books['everygame'].get('use_bet_proxy', False)
#     MAX_BET = books['everygame'].get('max_bet', GLOBAL_MAX_BET)
#     PROXY = SmartProxy.from_config(books['everygame'].get('proxy', {}))
#
#
# class BetWhale:
#     ACCOUNT_ID = books['betwhale'].get('account_id', 0)
#     IS_ACTIVE = books['betwhale'].get('is_active', False)
#     IS_BETTING_ACTIVE = books['betwhale'].get('is_betting_active', False)
#     USE_PROXY = books['betwhale'].get('use_proxy', False)
#     USE_BET_PROXY = books['betwhale'].get('use_bet_proxy', False)
#     BET_TIMEOUT = books['betwhale'].get('bet_timeout', 15)
#     MAX_BET = books['betwhale'].get('max_bet', GLOBAL_MAX_BET)
#     # If you have a rollover the min is $10,
#     # otherwise $3 will work.
#     MIN_BET_AMOUNT = books['betwhale'].get('min_bet_amount', 3.0)
#     PROXY = SmartProxy.from_config(books['betwhale'].get('proxy', {}))


class Nitro:
    ACCOUNT_ID = books['nitro'].get('account_id', 0)
    SITE_NAME = books['nitro'].get('site_name', 'Nitro')
    IS_ACTIVE = books['nitro'].get('is_active', False)
    IS_BETTING_ACTIVE = books['nitro'].get('is_betting_active', False)
    USE_PROXY = books['nitro'].get('use_proxy', False)
    USE_BET_PROXY = books['nitro'].get('use_bet_proxy', False)
    MAX_BET = books['nitro'].get('max_bet', 25)
    PROXY = SmartProxy.from_config(books['nitro'].get('proxy', {}))


class BUSR:
    ACCOUNT_ID = books['busr'].get('account_id', 0)
    SITE_NAME = books['busr'].get('site_name', 'BUSR')
    IS_ACTIVE = books['busr'].get('is_active', False)
    IS_BETTING_ACTIVE = books['busr'].get('is_betting_active', False)
    USE_PROXY = books['busr'].get('use_proxy', False)
    USE_BET_PROXY = books['busr'].get('use_bet_proxy', False)
    MAX_BET = books['busr'].get('max_bet', GLOBAL_MAX_BET)
    PROXY = SmartProxy.from_config(books['busr'].get('proxy', {}))


# --------- Not Implemented ---------
class BetUS:
    SITE_NAME = books['betus'].get('site_name', 'BetUS')
    IS_ACTIVE = books['betus'].get('is_active', False)
    IS_BETTING_ACTIVE = books['betus'].get('is_betting_active', False)
    USE_PROXY = books['betus'].get('use_proxy', False)
    USE_BET_PROXY = books['betus'].get('use_bet_proxy', False)
    MAX_BET = books['betus'].get('max_bet', GLOBAL_MAX_BET)


class BetNow:
    SITE_NAME = books['betnow'].get('site_name', 'BetNow')
    IS_ACTIVE = books['betnow'].get('is_active', False)
    IS_BETTING_ACTIVE = books['betnow'].get('is_betting_active', False)
    USE_PROXY = books['betnow'].get('use_proxy', False)
    USE_BET_PROXY = books['betnow'].get('use_bet_proxy', False)
    MAX_BET = books['betnow'].get('max_bet', GLOBAL_MAX_BET)
    PROXY = SmartProxy.from_config(books['betnow'].get('proxy', {}))


# Deposit/Withdraw info for stats
with open(os.path.join(root_dir, 'data/payments.json'), "r") as f:
    payment_data = json.load(f)
    BOOK_DEPOSITS = payment_data["BOOK_DEPOSITS"]
    BOOK_WITHDRAWS = payment_data["BOOK_WITHDRAWS"]
