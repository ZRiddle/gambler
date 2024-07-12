import datetime as dt
import json
import logging
import os
from typing import Optional

import grequests
import cloudscraper
import requests
import time

from src import global_config as conf
from src import leagues
from src.bet import auth, browsers
from src.bet.utils import red
from src.book.bovada.auth import *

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
BONUS_URL = "https://services.bovada.lv/services/wallet-gateway/v1/profiles/{}/bonuses?status=Opening,Open"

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
    leagues.Sport.NASCAR: ["motor-sports"],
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
_AUTH_TOKEN = {}


def clear_auth_token(account_id: int = conf.Bovada.ACCOUNT_ID):
    """Clear Bovada auth token."""
    global _AUTH_TOKEN
    try:
        del _AUTH_TOKEN[account_id]
    except:
        pass


def refresh_auth_if_bad(account_id: int = conf.Bovada.ACCOUNT_ID, force: bool = False):
    """Refresh Bovada auth token if bad."""
    clear_auth_token(account_id=account_id)
    logger.info("Checking Bovada auth token")
    # First check auth token with a txn query
    date_filter = (dt.datetime.utcnow() - dt.timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    url = TRANSACTION_HISTORY_URL.format(token=get_auth_token(account_id=account_id), date_filter=date_filter, scroll="")
    resp = requests.get(
        url,
        headers=get_headers_with_auth(account_id=account_id),
        cookies=get_cookies_with_auth(account_id=account_id),
        proxies=conf.Bovada.PROXY.get_dict(conf.Bovada.USE_BET_PROXY),
    )
    if resp.status_code == 401:
        logger.info(f"Auth token expired. Refreshing and retrying")
        refresh_auth_token(account_id=account_id)
        time.sleep(1)
        resp = requests.get(
            url,
            headers=get_headers_with_auth(account_id=account_id),
            cookies=get_cookies_with_auth(account_id=account_id),
            proxies=conf.Bovada.PROXY.get_dict(conf.Bovada.USE_BET_PROXY),
        )

    if resp.status_code != 200:
        logger.error(f"❌  Failed to refresh auth token: {resp.status_code} - {resp.text}")
        return
    logger.info("✅  Auth token is good")
    return


def refresh_auth_token(account_id: int = conf.Bovada.ACCOUNT_ID):
    """Refresh Bovada auth token file."""
    logger.debug("Refreshing Bovada auth token")
    clear_auth_token(account_id=account_id)
    authb = auth.AuthBackend(
        site=SITE_NAME.lower(),
        username=os.environ[BOVADA_USERNAME+str(account_id)],
        password=os.environ[BOVADA_PASSWORD],
    )
    driver = browsers.get_browser(headless=True, proxy=conf.Bovada.PROXY.get_dict(conf.Bovada.USE_BET_PROXY))
    driver = authb.authenticate_agent(driver)
    driver.quit()
    global _AUTH_TOKEN
    _AUTH_TOKEN[account_id] = get_auth_data(account_id=account_id)
    logger.debug("Auth token refreshed")


def get_auth_token(account_id: int = conf.Bovada.ACCOUNT_ID) -> str:
    return get_auth_data(account_id)["sid"]


def get_auth_data(account_id: int = conf.Bovada.ACCOUNT_ID) -> dict:
    """Get Bovada auth token."""
    global _AUTH_TOKEN
    if _AUTH_TOKEN.get(account_id) is None:
        filepath = _AUTH_TOKEN_FILEPATH
        if account_id > 0:
            filepath = f"{conf.Bovada.ACCOUNT_ID}" + _AUTH_TOKEN_FILEPATH
        if not os.path.exists(filepath):
            refresh_auth_token(account_id=account_id)
        with open(filepath, "r") as f:
            _AUTH_TOKEN[account_id] = json.load(f)
    return _AUTH_TOKEN[account_id]


def get_headers_with_auth(
    account_id: int = conf.Bovada.ACCOUNT_ID,
    base_headers: Optional[dict] = None,
) -> dict:
    """Get headers for Bovada API."""
    if base_headers:
        headers = {k: v for k, v in base_headers.items()}
    else:
        headers = {k: v for k, v in HEADERS.items()}
    auth_token = get_auth_token(account_id=account_id)
    headers["Authorization"] = f"Bearer {auth_token}"
    headers["X-Session-Id"] = f"Bearer {auth_token}"
    headers["X-Channel"] = "desktop"
    return headers


def get_cookies_with_auth(account_id: int = conf.Bovada.ACCOUNT_ID) -> dict:
    """Get cookies for Bovada API."""
    return get_auth_data(account_id)


def get_balance(
    log: bool = False,
    return_rollover_amount: bool = False,
    scraper=None,
    account_id: int = conf.Bovada.ACCOUNT_ID,
) -> float:
    """Get the balance."""
    if not scraper:
        scraper = get_scraper(auth=True, account_id=account_id)
    if return_rollover_amount:
        return get_rollover_remaining(scraper=scraper)
    if not _AUTH_TOKEN.get(account_id) or not _AUTH_TOKEN.get(account_id).get("sid"):
        return 0
    # headers = scraper.headers
    # for k, v in get_headers_with_auth(account_id=account_id).items():
    #     headers[k] = v
    try:
        resp = requests.get(
            BALANCE_URL.format(get_auth_token(account_id=account_id)),
            headers=get_headers_with_auth(account_id=account_id),
            cookies=get_cookies_with_auth(account_id=account_id),
            proxies=conf.Bovada.PROXY.get_dict(conf.Bovada.USE_BET_PROXY),
            verify=False,
        )
    except Exception as e:
        logger.error(red(f"Failed to get balance {e}"))
    if resp.status_code != 200:
        #logger.error(f"Bad Request: {resp.status_code} - {resp.text} - {resp.reason}")
        return 0
    for row in resp.json()[::-1]:
        if row["type"] == "Total":
            if log:
                logger.info(f"Balance: ${row['amount']}")
            return float(row["amount"])
    logger.error(f"Failed to get balance: {resp.text}")
    return 0


def get_rollover_remaining(scraper=None, account_id: int = conf.Bovada.ACCOUNT_ID) -> float:
    time.sleep(0.2)
    if not scraper:
        scraper = get_scraper(auth=True, account_id=account_id)
    if not _AUTH_TOKEN.get(account_id) or not _AUTH_TOKEN.get(account_id).get("sid"):
        return 0
    try:
        resp = requests.get(
            BONUS_URL.format(get_auth_token(account_id=account_id)),
            headers=get_headers_with_auth(account_id=account_id),
            cookies=get_cookies_with_auth(account_id=account_id),
            proxies=conf.Bovada.PROXY.get_dict(conf.Bovada.USE_BET_PROXY),
            verify=False,
        )
    except Exception as e:
        logger.error(red(f"Failed to get rollover: {e}"))
        return 0
    if resp.status_code != 200:
        #logger.error(f"Bad Request: {resp.status_code} - {resp.text} - {resp.reason}")
        return 0
    try:
        total = 0
        data = resp.json()
        for row in data:
            total_amt = row["playthroughGoal"] * row["productFactor"]["SPORTS"]
            total += (total_amt *(1 - row["playthrough"]))
        return total
    except:
        logger.error(red(f"Failed to get rollover: {resp.text}"))
        return 0


def update_auth(auth_cookie_str: str):
    """Split cookie str for auth tokens and save."""
    clear_auth_token()
    auth_data = parse_cookies(auth_cookie_str)
    with open(f"{conf.Bovada.ACCOUNT_ID}" + _AUTH_TOKEN_FILEPATH, "w") as f:
        json.dump(auth_data, f, indent=4)
    logger.info("New auth data:")
    for k, v in auth_data.items():
        logger.info(f"{k}: {v}")


def get_scraper(
    auth: bool = False,
    add_time: bool = True,
    account_id: int = conf.Bovada.ACCOUNT_ID,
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
    scraper.headers["Gsetting"] = "bolnasite"
    scraper.headers["Dnt"] = "1"
    if auth:
        auth_token = get_auth_token(account_id=account_id)
        scraper.headers["Authorization"] = f"Bearer {auth_token}"
        scraper.headers["X-Session-Id"] = f"Bearer {auth_token}"
        scraper.headers["X-Channel"] = "mobile"
        scraper.headers["Content-Type"] = "application/json"
        for name, value in get_cookies_with_auth(account_id=account_id).items():
            scraper.cookies.set_cookie(requests.cookies.create_cookie(name=name, value=str(value)))

    if add_time:
        scraper.headers["Actual-time"] = str(int(dt.datetime.utcnow().replace(tzinfo=dt.timezone.utc).timestamp()*1000))
        scraper.headers["iso-time"] = dt.datetime.utcnow().isoformat()
        scraper.headers["Utc-time"] = f"{dt.datetime.utcnow().strftime('%a, %d %b %Y %H:%M:%S GMT')}"
        scraper.headers["Utc-Offset"] = f"{int(abs(0 * 60))}"
        scraper.headers["Gmt-Offset"] = f"{0}"
    return scraper


if __name__ == "__main__":
    print(get_balance())
