import datetime as dt
import json
import logging
import os
import requests
import time

LOGIN_URL = ""
HEADERS = {
    "Accept": "application/json",
    "Accept-Language": "en-US,en;q=0.9",
    "Content-Type": "application/json",
    "Dnt": "1",
    "Gsetting": "bolnasite",
    "Origin": "https://sports.betonline.eu",
    "sec-ch-ua": "\"Not A(Brand\";v=\"99\", \"Google Chrome\";v=\"121\", \"Chromium\";v=\"121\"",
    "sec-ch-ua-Mobile": "?0",
    "contests": "na",
    "sec-ch-ua-Platform": "\"macOS\"",
    "Sec-Fetch-Dest": "empty",
    "Sec-Fetch-Mode": "cors",
    "Sec-Fetch-Site": "same-site",
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Utc-Offset": "420",
    "gmt-offset": "-7",
}

_BASE_SPORT_URL = "https://api-offering.betonline.ag/api/offering/Sports/"

BASE_URL = "https://sports.betonline.eu/"
WEBSITE_URL = "https://sports.betonline.eu/sportsbook/{sport}/{league}/game/{game_id}"
CONTEST_URL = _BASE_SPORT_URL + "get-contests-by-contest-type2"
LEAGUE_URL = _BASE_SPORT_URL + "offering-by-league"
SCHEDULE_TEXT_URL = _BASE_SPORT_URL + "offering-by-scheduletext"
MENU_URL = _BASE_SPORT_URL + "get-menu"
EVENT_URL = _BASE_SPORT_URL + "get-event"
ACCESS_TOKEN_URL = "https://api.betonline.ag/api/auth/realms/betonline/protocol/openid-connect/token"
BETSLIP_URL = "https://api-betslip.betonline.ag/betslip/place-bets"
TRANSACTION_HISTORY_URL = "https://api.betonline.ag/report/api/report/get-bet-history"
BALANCE_URL = "https://api.betonline.ag/customer/api/customer/update-balance"

# For esports
TOURNAMENT_URL = "https://ultraplay.betonline.eu/api/bettingfeed/preview/markets/bytournament?LangCode=en-US&TournamentId={}"
EVENTS_URL = "https://ultraplay.betonline.eu/api/bettingfeed/prematch/events?LangCode=en-US"

_BAD_LEAGUE_MATCHES = [
    "props", "divisions", "conferences", "draft",
    "specials", "outrights", "futures",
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


def build_txn_payload(n_days: int = 1) -> dict:
    now = dt.datetime.now()
    date_filter = (now - dt.timedelta(days=n_days)).strftime("%Y-%m-%dT00:00:00.000Z")
    return {
        'Id': None,
        'EndDate': (dt.datetime.now() + dt.timedelta(hours=7)).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        'StartDate': date_filter,
        'Status': None,
        'Product': None,
        'WagerType': None,
        'FreePlayFlag': None,
        'StartPosition': 0,
        'TotalPerPage': 100,
        'IsDailyFigureReport': False,
    }


def refresh_auth_if_bad():
    """Refresh BetOnline auth token if bad."""
    logger.info("Checking BetOnline auth token")
    # First check auth token with a txn query

    resp = requests.post(TRANSACTION_HISTORY_URL, json=build_txn_payload(1), headers=get_headers_with_auth(True))
    if resp.status_code == 401:
        logger.info(f"Auth token expired. Refreshing and retrying")
        refresh_auth_token()
        time.sleep(1)
        resp = requests.post(TRANSACTION_HISTORY_URL, json=build_txn_payload(1), headers=get_headers_with_auth(True))

    if resp.status_code != 200:
        logger.error(f"❌ Failed to refresh Auth Token: {resp.status_code} - {resp.text}")
        return
    logger.info("✅ Auth token is good")
    return


def refresh_auth_token():
    """Refresh BetOnline auth token file."""
    logger.debug("Refreshing BetOnline auth token")
    global _AUTH_DATA
    _AUTH_DATA = None

    # Get the refresh token
    with open(_AUTH_TOKEN_FILEPATH, "r") as f:
        data = json.load(f)
    body = f"grant_type=refresh_token&refresh_token={data['refresh_token']}&client_id=betonline-web"
    headers = {k: v for k, v in HEADERS.items()}
    headers["Content-Type"] = "application/x-www-form-urlencoded"
    resp = requests.post(
        "https://api.betonline.ag/api/auth/realms/betonline/protocol/openid-connect/token",
        data=body,
        headers=headers,
    )
    if resp.status_code != 200:
        logger.error(f"Failed to refresh auth token: {resp.status_code} - {resp.text} - {resp.reason}")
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
            raise ValueError("Auth token file does not exist")
        with open(_AUTH_TOKEN_FILEPATH, "r") as f:
            _AUTH_DATA = json.load(f)
    return _AUTH_DATA


def get_headers_with_auth(add_current_time: bool = False) -> dict:
    """Get headers for BetOnline API."""
    headers = {k: v for k, v in HEADERS.items()}
    auth_data = get_auth_data()
    headers["Authorization"] = f"Bearer {auth_data['access_token']}"
    headers["X-Channel"] = "desktop"
    headers["X-Version"] = "2.0"
    if add_current_time:
        headers["actual-time"] = str(int(dt.datetime.now().timestamp()*1000))
        headers["iso-time"] = dt.datetime.now().isoformat()
    return headers


def build_js_request(url, headers: dict, payload: dict) -> str:
    jsrequest = "var xhr = new XMLHttpRequest();\n"
    jsrequest += f"xhr.open('POST', '{url}', false);\n"
    for k, v in headers.items():
        jsrequest += f"xhr.setRequestHeader('{k}', '{v}');\n"
    param_str = json.dumps(payload).replace(" ", "")
    jsrequest += f"xhr.send(JSON.stringify({param_str}));\n"
    jsrequest += "return xhr.response;"
    return jsrequest


def get_balance(log: bool = False) -> float:
    """Get the balance."""
    resp = requests.post(BALANCE_URL, headers=get_headers_with_auth())
    if resp.status_code != 200:
        logger.error(f"Bad Request: {resp.status_code} - {resp.text} - {resp.reason}")
        return 0
    try:
        balance = float(resp.json()["Profile"]["TotalBalance"])
    except Exception as e:
        logger.error(f"Failed to parse balance: {resp.text} - {e}")
        balance = 0
    if log:
        logger.info(f"Balance: ${balance}")
    return balance
