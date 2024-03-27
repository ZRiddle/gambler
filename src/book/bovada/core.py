import datetime as dt
import logging
import os
import grequests
import requests
import time

from src import leagues
from src.bet import auth, browsers

# Setup Logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

formatter = logging.Formatter(
    '%(asctime)s \x1b[34m[Bovada]\x1b[0m    %(message)s',
    datefmt='[%H:%M:%S]'
)

stream_handler = logging.StreamHandler()
stream_handler.setLevel(logging.DEBUG)
stream_handler.setFormatter(formatter)
logger.addHandler(stream_handler)

SITE_NAME = "Bovada"
DATE_FMT = "%Y-%m-%dT%H:%M:%S"  # TODO - move to const

WEBSITE_URL = "https://www.bovada.lv/sports{}"
BASE_URL = "https://www.bovada.lv/services/sports/event/coupon/events/A/description/{}?marketFilterId=def&preMatchOnly=true&eventsLimit=5000&lang=en"
BASE_URL_W_OFFSET = "https://www.bovada.lv/services/sports/event/coupon/events/A/description/{sport_name}?marketFilterId=def&preMatchOnly=true&eventsLimit={event_limit}&eventsOffset={event_offset}&lang=en"
EVENT_URL = "https://www.bovada.lv/services/sports/event/coupon/events/A/description/{}?lang=en"
INFO_URL = "https://services.bovada.lv/services/sports/event/v2/nav/A/description/{}?lang=en"
LEAGUE_LIST_URL = "https://services.bovada.lv/services/sports/event/v2/nav/A/description/{}?azSorting=true&lang=en"
BETSLIP_URL = "https://services.bovada.lv/services/sports/bet/betslip"
BETSLIP_STATUS_URL = "https://services.bovada.lv/services/sports/bet/betslip/{}"
MAX_BET_URL = BETSLIP_STATUS_URL.format("maxStake")
TRANSACTION_HISTORY_URL = "https://services.bovada.lv/services/transaction-group/v1/profiles/{token}/transactions?createdAtFrom={date_filter}&size=50&categoryPrefix=&categoryPrefixExclusion=BN-LK-CA,BN-ULK-CA&outcome=&scroll={scroll}&language=en&summary=true"
LOGIN_URL = "https://services.bovada.lv/services/login-service/v1/login"
BALANCE_URL = "https://services.bovada.lv/services/wallet-gateway/v1/profiles/{}/balances"
OUTCOME_UPDATE_URL = "https://services.bovada.lv/services/sports/bet/betslip?outcomeId=A:{outcome_id}:1"


URL_PARAMS = {
    leagues.Sport.AUSSIE_RULES: ["aussie-rules"],
    leagues.Sport.BADMINTON: ["badminton"],
    leagues.Sport.BASEBALL: ["baseball"],
    leagues.Sport.BASKETBALL: ["basketball"],
    leagues.Sport.BOXING: ["boxing"],
    leagues.Sport.CRICKET: ["cricket"],
    leagues.Sport.DARTS: ["darts"],
    leagues.Sport.ESPORTS: ["esports"],
    leagues.Sport.FOOTBALL: ["football"],
    leagues.Sport.FLOORBALL: ["floorball"],
    leagues.Sport.FUTSAL: ["futsal"],
    leagues.Sport.GOLF: ["golf"],
    leagues.Sport.HANDBALL: ["handball"],
    leagues.Sport.HOCKEY: ["hockey"],
    leagues.Sport.MMA: ["ufc-mma"],
    leagues.Sport.RUGBY_UNION: ["rugby-union"],
    leagues.Sport.SOCCER: ["soccer"],
    leagues.Sport.SNOOKER: ["snooker"],
    leagues.Sport.TENNIS: ["tennis"],
    leagues.Sport.TABLE_TENNIS: ["table-tennis"],
    leagues.Sport.VOLLEYBALL: ["volleyball"],
    leagues.POLITICS: ["politics", "us-politics"],
}


HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/75.0.3770.142 Safari/537.36",
    "Dnt": "1",
    "Gsetting": "bolnasite",
}

BOVADA_USERNAME = "BOVADA_USERNAME"
BOVADA_PASSWORD = "BOVADA_PASSWORD"
_AUTH_TOKEN_FILEPATH = ".bovada_auth_token"
_AUTH_TOKEN = None


def clear_auth_token():
    """Clear Bovada auth token."""
    global _AUTH_TOKEN
    _AUTH_TOKEN = None


def refresh_auth_if_bad():
    """Refresh Bovada auth token if bad."""
    clear_auth_token()
    logger.info("Checking Bovada auth token")
    # First check auth token with a txn query
    date_filter = (dt.datetime.utcnow() - dt.timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    url = TRANSACTION_HISTORY_URL.format(token=get_auth_token(), date_filter=date_filter, scroll="")
    resp = requests.get(url, headers=get_headers_with_auth(), cookies=get_cookies_with_auth())
    if resp.status_code == 401:
        logger.info(f"Auth token expired. Refreshing and retrying")
        refresh_auth_token()
        time.sleep(1)
        resp = requests.get(url, headers=get_headers_with_auth(), cookies=get_cookies_with_auth())

    elif resp.status_code != 200:
        logger.error(f"❌  Failed to refresh auth token: {resp.status_code} - {resp.text}")
        return
    logger.info("✅  Auth token is good")
    return

def refresh_auth_token():
    """Refresh Bovada auth token file."""
    logger.debug("Refreshing Bovada auth token")
    clear_auth_token()
    authb = auth.AuthBackend(
        site=SITE_NAME.lower(),
        username=os.environ[BOVADA_USERNAME],
        password=os.environ[BOVADA_PASSWORD],
    )
    driver = browsers.get_browser(headless=True, proxy=False)
    driver = authb.authenticate_agent(driver)
    driver.quit()
    global _AUTH_TOKEN
    _AUTH_TOKEN = get_auth_token()
    logger.debug("Auth token refreshed")


def get_auth_token() -> str:
    """Get Bovada auth token."""
    global _AUTH_TOKEN
    if _AUTH_TOKEN is None:
        if not os.path.exists(_AUTH_TOKEN_FILEPATH):
            refresh_auth_token()
        with open(_AUTH_TOKEN_FILEPATH, "r") as f:
            _AUTH_TOKEN = f.read().strip()
    return _AUTH_TOKEN


def get_headers_with_auth() -> dict:
    """Get headers for Bovada API."""
    headers = {k: v for k, v in HEADERS.items()}
    auth_token = get_auth_token()
    headers["Authorization"] = f"Bearer {auth_token}"
    headers["X-Session-Id"] = f"Bearer {auth_token}"
    headers["X-Channel"] = "desktop"
    return headers


def get_cookies_with_auth() -> dict:
    """Get cookies for Bovada API."""
    return {
        "sid": get_auth_token(),
        "JSESSIONID": "CEF7ED21C618FD2855E1287CCFDAA614",
        "TS018b8cb2030": "011c38c90b77b64d396edb7d2d8635a1141dfe4596ea6d68cb988bde25b9afbf15d0c196ca487cd93784b57fdf9e8f6e31c73e5ec9",
    }


def get_balance(log: bool = False) -> float:
    """Get the balance."""
    resp = requests.get(
        BALANCE_URL.format(get_auth_token()),
        headers=get_headers_with_auth(),
        cookies=get_cookies_with_auth(),
    )
    if resp.status_code != 200:
        logger.error(f"Bad Request: {resp.status_code} - {resp.text} - {resp.reason}")
        return 0
    for row in resp.json()[::-1]:
        if row["type"] == "Total":
            if log:
                logger.info(f"Balance: ${row['amount']}")
            return float(row["amount"])
    logger.error(f"Failed to get balance: {resp.text}")
    return 0


if __name__ == "__main__":
    refresh_auth_token()
