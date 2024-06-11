from collections import OrderedDict
import datetime as dt
import json
import logging
import os

import cloudscraper
import time

from src import global_config as conf
from src.utils.proxy import get_smart_proxy_dict

GMT_OFFSET = 0

LOGIN_URL = ""
HEADERS = {
    "Accept": "application/json",
    "Accept-Language": "en-US,en;q=0.9",
    "Content-Type": "application/json",
    "Dnt": "1",
    "Connection": "keep-alive",
    # "Cache-Control": "max-age=0",
    "contests": "na",
    "Gsetting": "sbnasite",
    "Origin": "https://sports.sportsbetting.eu",
    "Host": "api.sportsbetting.ag",
    "sec-ch-ua": '"Chromium";v="122", "Not(A:Brand";v="24", "Google Chrome";v="122"',
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": "\"macOS\"",
    "Sec-Fetch-Dest": "empty",
    "Sec-Fetch-Mode": "cors",
    "Referer": "https://www.sportsbetting.ag/",
    "Sec-Fetch-User": "?1",
    "Sec-Fetch-Site": "same-site",
    # "Upgrade-Insecure-Requests": "1",
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Utc-Offset": f"{int(abs(GMT_OFFSET*60))}",
    "Gmt-Offset": f"{GMT_OFFSET}",
}

_BASE_SPORT_URL = "https://api-offering.sportsbetting.ag/api/offering/Sports/"

BASE_ADDRESS_RAW = "sports.sportsbetting.ag"
BASE_URL = "https://sports.sportsbetting.ag/"
WEBSITE_URL = "https://sports.sportsbetting.ag/sportsbook/{sport}/{league}/game/{game_id}"
CONTEST_URL = _BASE_SPORT_URL + "get-contests-by-contest-type2"
LEAGUE_URL = _BASE_SPORT_URL + "offering-by-league"
SCHEDULE_TEXT_URL = _BASE_SPORT_URL + "offering-by-scheduletext"
MENU_URL = _BASE_SPORT_URL + "get-menu"
EVENT_URL = _BASE_SPORT_URL + "get-event"
ACCESS_TOKEN_URL = "https://api.sportsbetting.ag/api/auth/realms/sportsbetting/protocol/openid-connect/token"
BETSLIP_URL = "https://api-betslip.sportsbetting.ag/betslip/place-bets"
BETSLIP_INFO_URL = "https://api-betslip.sportsbetting.ag/betslip/add-line"
BETSLIP_MAX_URL = "https://api-betslip.sportsbetting.ag/betslip/risk-max-limit"
TRANSACTION_HISTORY_URL = "https://api.sportsbetting.ag/report/api/report/get-bet-history"
#BALANCE_URL = "https://api.sportsbetting.ag/customer/api/customer/update-balance"
BALANCE_URL = "https://api.sportsbetting.ag/customer/api/customer/get-my-balance"

# For esports
TOURNAMENT_URL = "https://ultraplay.sportsbetting.eu/api/bettingfeed/preview/markets/bytournament?LangCode=en-US&TournamentId={}"
EVENTS_URL = "https://ultraplay.sportsbetting.eu/api/bettingfeed/prematch/events?LangCode=en-US"

ALT_BASEBALL_LINKS = [
    "adj%20run%20line",
    "alt%20run%20line",
    "r%2Bh%2Be",
]

# Setup Logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

formatter = logging.Formatter(
    '%(asctime)s \x1b[34m[SBetting]\x1b[0m  %(message)s',
    datefmt='[%H:%M:%S]'
)

stream_handler = logging.StreamHandler()
stream_handler.setLevel(logging.DEBUG)
stream_handler.setFormatter(formatter)
logger.addHandler(stream_handler)

SITE_NAME = "SBetting"


_AUTH_TOKEN_FILEPATH = ".sbetting_auth_token"
_AUTH_DATA: dict = None


def is_bad_league(league_name: str) -> bool:
    for match in conf.SBetting.BAD_LEAGUES:
        if match.lower() in league_name.lower():
            return True
    return False


def build_txn_payload(n_days: int = 7, page_num: int = 0) -> dict:
    now = dt.datetime.utcnow()
    date_filter = (now - dt.timedelta(days=n_days)).strftime("%Y-%m-%dT00:00:00.000Z")
    return {
        'Id': None,
        'EndDate': (dt.datetime.utcnow()).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        'StartDate': date_filter,
        'Status': None,
        'Product': None,
        'WagerType': None,
        'FreePlayFlag': None,
        'StartPosition': int(page_num * 100),
        'TotalPerPage': 100,
        'IsDailyFigureReport': False,
    }


def clear_auth_data():
    """Clear auth data."""
    global _AUTH_DATA
    _AUTH_DATA = None


def refresh_auth_if_bad(force: bool = False):
    """Refresh sportsbetting auth token if bad."""
    if not conf.SBetting.IS_ACTIVE:
        return
    clear_auth_data()
    if force:
        return refresh_auth_token()
    logger.info("Checking SportsBetting auth token")
    # First check auth token with a txn query
    scraper = get_scraper(auth=True)
    resp = scraper.post(BALANCE_URL, proxies=get_smart_proxy_dict(conf.SBetting.USE_BET_PROXY))
    # logger.debug(f"User-Agent: {scraper.headers['User-Agent']}")
    if resp.status_code == 401:
        logger.info(f"Auth token expired. Refreshing and retrying")
        refresh_auth_token()
        time.sleep(0.4)
        scraper = get_scraper(auth=True, add_time=True)
        resp = scraper.post(
            TRANSACTION_HISTORY_URL,
            json=build_txn_payload(1),
            proxies=get_smart_proxy_dict(conf.SBetting.USE_BET_PROXY),
        )

    if resp.status_code != 200:
        logger.error(f"❌  Failed to refresh Auth Token: {resp.status_code} - {resp.text[:300]}")
        return
    logger.info("✅  Auth token is good")
    return


def refresh_auth_token():
    """Refresh sportsbetting auth token file."""
    logger.debug("Refreshing SportsBetting auth token")
    global _AUTH_DATA
    _AUTH_DATA = None

    # Get the refresh token
    with open(_AUTH_TOKEN_FILEPATH, "r") as f:
        data = json.load(f)
    body = f"grant_type=refresh_token&refresh_token={data['refresh_token']}&client_id=sportsbetting-web"
    scraper = get_scraper()
    scraper.headers["Content-type"] = "application/x-www-form-urlencoded"
    scraper.headers["Origin"] = "https://www.sportsbetting.ag"
    scraper.headers["Accept"] = "*/*"
    scraper.headers["Accept-Encoding"] = "gzip, deflate, br"
    resp = scraper.post(
        ACCESS_TOKEN_URL,
        data=body,
        proxies=get_smart_proxy_dict(conf.SBetting.USE_BET_PROXY),
    )
    if resp.status_code != 200:
        logger.error(f"❌  Failed to refresh auth token: {resp.status_code} - {resp.text} - {resp.reason}")
        raise ValueError("Failed to refresh auth token")
    # Save data
    with open(_AUTH_TOKEN_FILEPATH, "w") as f:
        json.dump(resp.json(), f, indent=4)

    _AUTH_DATA = get_auth_data()
    logger.debug("✅  Auth token refreshed")


def get_auth_data() -> str:
    """Get SportsBetting auth token."""
    global _AUTH_DATA
    if _AUTH_DATA is None:
        if not os.path.exists(_AUTH_TOKEN_FILEPATH):
            raise ValueError(f"Auth token file does not exist: {_AUTH_TOKEN_FILEPATH}")
        with open(_AUTH_TOKEN_FILEPATH, "r") as f:
            _AUTH_DATA = json.load(f)
    return _AUTH_DATA


def build_js_request(url, headers: dict, payload: dict) -> str:
    jsrequest = "var xhr = new XMLHttpRequest();\n"
    jsrequest += f"xhr.open('POST', '{url}', false);\n"
    for k, v in headers.items():
        jsrequest += f"xhr.setRequestHeader('{k}', '{v}');\n"
    param_str = json.dumps(payload).replace(" ", "")
    jsrequest += f"xhr.send(JSON.stringify({param_str}));\n"
    jsrequest += "return xhr.response;"
    return jsrequest


def get_balance(
    log: bool = False,
    return_rollover_amount: bool = False,
    return_fp_amount: bool = False,
    account_id: int = 0,
) -> float:
    """Get the balance."""
    scraper = get_scraper(auth=True)
    resp = scraper.post(BALANCE_URL, proxies=get_smart_proxy_dict(conf.SBetting.USE_BET_PROXY))
    if resp.status_code == 401:
        logger.info(f"Auth token expired. Refreshing and retrying")
        refresh_auth_token()
        time.sleep(0.4)
        scraper = get_scraper(auth=True)
        resp = scraper.post(BALANCE_URL)
    if resp.status_code != 200:
        #logger.error(f"Bad Request: {resp.status_code} - {resp.text[:10]} - {resp.reason}")
        return 0
    try:
        if return_rollover_amount:
            return float(resp.json()["RolloverAmount"]) - float(resp.json()["RolloverReached"])
        if return_fp_amount:
            return float(resp.json()["FreePlayBalance"] or 0)
        balance = float(resp.json()["CashBalance"] or 0) + float(resp.json()["FreePlayBalance"] or 0)
        #balance = float(resp.json()["Profile"]["TotalBalance"])
    except Exception as e:
        logger.error(f"Failed to parse balance: {resp.text[:10]} - {e}")
        balance = 0
    if log:
        logger.info(f"Balance: ${balance}")
    return balance


def get_scraper(
    auth: bool = False,
    add_time: bool = True,
    **kwargs
):
    """Get a cloudscraper."""
    scraper = cloudscraper.create_scraper(
        browser={
            'browser': 'chrome',
            'platform': 'ios',
            'mobile': True
        },
        **kwargs
    )
    scraper.headers["Contests"] = "na"
    scraper.headers["gsetting"] = "sbnasite"
    scraper.headers["Dnt"] = "1"
    scraper.headers["Updatetoken"] = "1"
    if auth:
        auth_data = get_auth_data()
        scraper.headers["Authorization"] = f"Bearer {auth_data['access_token']}"
    if add_time:
        scraper.headers["Actual-time"] = str(int(dt.datetime.utcnow().replace(tzinfo=dt.timezone.utc).timestamp()*1000))
        scraper.headers["iso-time"] = dt.datetime.utcnow().isoformat()
        scraper.headers["Utc-time"] = f"{dt.datetime.utcnow().strftime('%a, %d %b %Y %H:%M:%S GMT')}"
        scraper.headers["Utc-Offset"] = "0"
        scraper.headers["Gmt-Offset"] = "0"
    return scraper


if __name__ == "__main__":
    print(get_balance())
