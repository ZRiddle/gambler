from collections import OrderedDict
import datetime as dt
import json
import logging
import os

import cloudscraper
import requests
import time

# from http.client import HTTPConnection
# HTTPConnection.debuglevel = 1
# logging.basicConfig()
# logging.getLogger().setLevel(logging.DEBUG)
# requests_log = logging.getLogger("requests.packages.urllib3")
# requests_log.setLevel(logging.DEBUG)
# requests_log.propagate = True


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
    "Gsetting": "bolnasite",
    "Origin": "https://sports.betonline.eu",
    "Host": "api.betonline.ag",
    "sec-ch-ua": '"Chromium";v="122", "Not(A:Brand";v="24", "Google Chrome";v="122"',
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": "\"macOS\"",
    "Sec-Fetch-Dest": "empty",
    "Sec-Fetch-Mode": "cors",
    "Referer": "https://www.betonline.ag/",
    "Sec-Fetch-User": "?1",
    "Sec-Fetch-Site": "same-site",
    # "Upgrade-Insecure-Requests": "1",
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Utc-Offset": f"{int(abs(GMT_OFFSET*60))}",
    "Gmt-Offset": f"{GMT_OFFSET}",
}

_BASE_SPORT_URL = "https://api-offering.betonline.ag/api/offering/Sports/"

BASE_ADDRESS_RAW = "sports.betonline.ag"
BASE_URL = "https://sports.betonline.ag/"
WEBSITE_URL = "https://sports.betonline.ag/sportsbook/{sport}/{league}/game/{game_id}"
CONTEST_URL = _BASE_SPORT_URL + "get-contests-by-contest-type2"
LEAGUE_URL = _BASE_SPORT_URL + "offering-by-league"
SCHEDULE_TEXT_URL = _BASE_SPORT_URL + "offering-by-scheduletext"
MENU_URL = _BASE_SPORT_URL + "get-menu"
EVENT_URL = _BASE_SPORT_URL + "get-event"
ACCESS_TOKEN_URL = "https://api.betonline.ag/api/auth/realms/betonline/protocol/openid-connect/token"
BETSLIP_URL = "https://api-betslip.betonline.ag/betslip/place-bets"
BETSLIP_MAX_URL = "https://api-betslip.betonline.ag/betslip/risk-max-limit"
TRANSACTION_HISTORY_URL = "https://api.betonline.ag/report/api/report/get-bet-history"
BALANCE_URL = "https://api.betonline.ag/customer/api/customer/get-my-balance"

# For esports
TOURNAMENT_URL = "https://ultraplay.betonline.eu/api/bettingfeed/preview/markets/bytournament?LangCode=en-US&TournamentId={}"
EVENTS_URL = "https://ultraplay.betonline.eu/api/bettingfeed/prematch/events?LangCode=en-US"

_BAD_LEAGUE_MATCHES = [
    "props", "divisions", "conferences", "draft",
    "specials", "outrights", "futures", "mlb series",
    "nhl 3 way",
]
# Setup Logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

formatter = logging.Formatter(
    '%(asctime)s \x1b[34m[BetOnline]\x1b[0m %(message)s',
    datefmt='[%H:%M:%S]'
)

stream_handler = logging.StreamHandler()
stream_handler.setLevel(logging.DEBUG)
stream_handler.setFormatter(formatter)
logger.addHandler(stream_handler)

SITE_NAME = "BetOnline"


BETONLINE_USERNAME = "BETONLINE_USERNAME"
BETONLINE_PASSWORD = "BETONLINE_PASSWORD"
_AUTH_TOKEN_FILEPATH = ".betonline_auth_token"
_AUTH_DATA: dict = None


def is_bad_league(league_name: str) -> bool:
    for match in _BAD_LEAGUE_MATCHES:
        if match.lower() in league_name.lower():
            return True
    return False


def clear_auth_data():
    """Clear auth data."""
    global _AUTH_DATA
    _AUTH_DATA = None


def build_txn_payload(n_days: int = 1) -> dict:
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
        'StartPosition': 0,
        'TotalPerPage': 100,
        'IsDailyFigureReport': False,
    }


def refresh_auth_if_bad(force: bool = False):
    """Refresh BetOnline auth token if bad."""
    clear_auth_data()
    logger.info("Checking BetOnline auth token")
    # First check auth token with a txn query
    scraper = get_scraper(auth=True)
    resp = scraper.post(BALANCE_URL)
    # logger.debug(f"User-Agent: {scraper.headers['User-Agent']}")
    if resp.status_code == 401:
        logger.info(f"Auth token expired. Refreshing and retrying")
        refresh_auth_token()
        time.sleep(0.4)
        scraper = get_scraper(auth=True, add_time=True)
        resp = scraper.post(
            TRANSACTION_HISTORY_URL,
            json=build_txn_payload(1),
        )

    if resp.status_code != 200:
        logger.error(f"❌  Failed to refresh Auth Token: {resp.status_code} - {resp.text[:300]}")
        return
    logger.info("✅  Auth token is good")
    return


def refresh_auth_token(force: bool = False):
    """Refresh BetOnline auth token file."""
    logger.debug("Refreshing BetOnline auth token")
    global _AUTH_DATA
    _AUTH_DATA = None

    # Get the refresh token
    with open(_AUTH_TOKEN_FILEPATH, "r") as f:
        data = json.load(f)
    body = f"grant_type=refresh_token&refresh_token={data['refresh_token']}&client_id=betonline-web"
    scraper = get_scraper()
    scraper.headers["Content-type"] = "application/x-www-form-urlencoded"
    scraper.headers["Origin"] = "https://www.betonline.ag"
    scraper.headers["Accept"] = "*/*"
    scraper.headers["Accept-Encoding"] = "gzip, deflate, br"
    resp = scraper.post(
        ACCESS_TOKEN_URL,
        data=body,
    )
    if resp.status_code != 200:
        logger.error(f"❌  Failed to refresh auth token: {resp.status_code} - {resp.text} - {resp.reason}")
        raise ValueError("Failed to refresh auth token")
    # Save data
    with open(_AUTH_TOKEN_FILEPATH, "w") as f:
        json.dump(resp.json(), f, indent=4)

    _AUTH_DATA = get_auth_data()
    logger.debug("Auth token refreshed")


def get_auth_data() -> str:
    """Get BetOnline auth token."""
    global _AUTH_DATA
    if _AUTH_DATA is None:
        if not os.path.exists(_AUTH_TOKEN_FILEPATH):
            raise ValueError(f"Auth token file does not exist: {_AUTH_TOKEN_FILEPATH}")
        with open(_AUTH_TOKEN_FILEPATH, "r") as f:
            _AUTH_DATA = json.load(f)
    return _AUTH_DATA


# def get_headers_with_auth(add_current_time: bool = False, headers: dict = None) -> dict:
#     """Get headers for BetOnline API."""
#     if not headers:
#         headers = {k: v for k, v in HEADERS.items()}
#
#     auth_data = get_auth_data()
#     headers["Authorization"] = f"Bearer {auth_data['access_token']}"
#     headers["X-Channel"] = "desktop"
#     headers["X-Version"] = "2.0"
#     for k, v in HEADERS.items():
#         if k not in headers:
#             headers[k] = v
#     if add_current_time:
#         headers["Actual-time"] = str(int(dt.datetime.now().timestamp()*1000))
#         headers["iso-time"] = dt.datetime.now().isoformat()
#         headers["Utc-time"] = f"{dt.datetime.now().strftime('%a, %d %b %Y %H:%M:%S GMT')}"
#     return headers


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
    account_id: int = 0,
) -> float:
    """Get the balance."""
    scraper = get_scraper(auth=True)
    resp = scraper.post(BALANCE_URL)
    if resp.status_code == 401:
        logger.info(f"Auth token expired. Refreshing and retrying")
        refresh_auth_token()
        time.sleep(0.4)
        scraper = get_scraper(auth=True)
        resp = scraper.post(BALANCE_URL)
    if resp.status_code != 200:
        logger.error(f"Bad Request: {resp.status_code} - {resp.reason} - {resp.text[:200]}")
        return 0
    try:
        if return_rollover_amount:
            return float(resp.json()["RolloverAmount"]) - float(resp.json()["RolloverReached"])
        balance = float(resp.json()["CashBalance"] or 0) + float(resp.json()["FreePlayBalance"] or 0)
    except Exception as e:
        logger.error(f"Failed to parse balance: {resp.text} - {e}")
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
    scraper.headers["Accept"] = "application/json, text/plain, */*"
    scraper.headers["Contests"] = "na"
    scraper.headers["gsetting"] = "bolnasite"
    scraper.headers["Dnt"] = "1"
    if auth:
        auth_data = get_auth_data()
        scraper.headers["Authorization"] = f"Bearer {auth_data['access_token']}"
    if add_time:
        scraper.headers["Actual-time"] = str(int(dt.datetime.utcnow().replace(tzinfo=dt.timezone.utc).timestamp()*1000))
        scraper.headers["iso-time"] = dt.datetime.utcnow().isoformat()
        scraper.headers["Utc-time"] = f"{dt.datetime.utcnow().strftime('%a, %d %b %Y %H:%M:%S GMT')}"
        scraper.headers["Utc-Offset"] = f"{int(abs(GMT_OFFSET * 60))}"
        scraper.headers["Gmt-Offset"] = f"{GMT_OFFSET}"
    return scraper
