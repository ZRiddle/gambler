import datetime as dt
import json
import logging
import os
import time

import grequests
import cloudscraper
import requests
from bs4 import BeautifulSoup
import re

from src import global_config as conf
from src.bet.utils import red

# Setup Logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

formatter = logging.Formatter(
    '%(asctime)s \x1b[34m[BUSR]\x1b[0m      %(message)s',
    datefmt='[%H:%M:%S]'
)

stream_handler = logging.StreamHandler()
stream_handler.setLevel(logging.DEBUG)
stream_handler.setFormatter(formatter)
logger.addHandler(stream_handler)

SITE_NAME = "BUSR"
DATE_FMT = "%Y-%m-%dT%H:%M:%S"  # TODO - move to const

WEBSITE_URL = "https://engine.busr.ag/sports/home"
ROLLOVER_URL = "https://engine.busr.ag/my-account/get-info-rollover"
MENU_URL = "https://engine.busr.ag/sports_api/get-menu"
TRANSACTION_HISTORY_URL = "https://engine.busr.ag/history/get-player-history"


BASE_URL = "https://www.bovada.lv/services/sports/event/coupon/events/A/description/{}?marketFilterId=def&preMatchOnly=true&eventsLimit=5000&lang=en"
BASE_URL_W_OFFSET = "https://www.bovada.lv/services/sports/event/coupon/events/A/description/{sport_name}?marketFilterId=def&preMatchOnly=true&eventsLimit={event_limit}&eventsOffset={event_offset}&lang=en"
EVENT_URL = "https://www.bovada.lv/services/sports/event/coupon/events/A/description/{}?lang=en"
INFO_URL = "https://services.bovada.lv/services/sports/event/v2/nav/A/description/{}?lang=en"
LEAGUE_LIST_URL = "https://services.bovada.lv/services/sports/event/v2/nav/A/description/{}?azSorting=true&lang=en"

BETSLIP_URL = "https://services.bovada.lv/services/sports/bet/betslip"
BETSLIP_STATUS_URL = "https://services.bovada.lv/services/sports/bet/betslip/{}"
MAX_BET_URL = BETSLIP_STATUS_URL.format("maxStake")


GOOD_COOKIES = ["__zlcmid", "websession", "XSRF-TOKEN", "gamingstation_session"]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/75.0.3770.142 Safari/537.36",
    "Dnt": "1",
    "Gsetting": "bolnasite",
}

_AUTH_TOKEN_FILEPATH = ".busr_auth_token"
_AUTH_TOKEN = {}


def clear_auth_token(account_id: int = conf.BUSR.ACCOUNT_ID):
    """Clear BUSR auth token."""
    global _AUTH_TOKEN
    try:
        del _AUTH_TOKEN[account_id]
    except:
        pass


def refresh_auth_if_bad(account_id: int = conf.BUSR.ACCOUNT_ID, force: bool = False):
    """Refresh BUSR auth token if bad."""
    clear_auth_token(account_id=account_id)
    logger.info("Checking BUSR auth token")
    # First check auth token with a txn query
    date_filter = (dt.datetime.utcnow() - dt.timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    #url = TRANSACTION_HISTORY_URL.format(token=get_auth_token(account_id=account_id), date_filter=date_filter, scroll="")
    url = WEBSITE_URL
    resp = requests.get(
        url,
        cookies=get_cookies_with_auth(account_id=account_id),
        proxies=conf.BUSR.PROXY.get_dict(conf.BUSR.USE_BET_PROXY),
    )
    if resp.status_code == 401:
        logger.info(f"Auth token expired. Refreshing and retrying")
        refresh_auth_token(account_id=account_id)
        time.sleep(1)
        resp = requests.get(
            url,
            cookies=get_cookies_with_auth(account_id=account_id),
            proxies=conf.BUSR.PROXY.get_dict(conf.BUSR.USE_BET_PROXY),
        )

    if resp.status_code != 200:
        logger.error(f"❌  Failed to refresh auth token: {resp.status_code} - {resp.text}")
        return
    logger.info("✅  Auth token is good")
    return


def refresh_auth_token(account_id: int = conf.BUSR.ACCOUNT_ID):
    """Refresh BUSR auth token file."""
    logger.debug("Refreshing BUSR auth token")
    clear_auth_token(account_id=account_id)

    logger.debug("❌ Not implemented yet")


def get_auth_data(account_id: int = conf.BUSR.ACCOUNT_ID) -> dict:
    """Get BUSR auth token."""
    global _AUTH_TOKEN
    if _AUTH_TOKEN.get(account_id) is None:
        filepath = _AUTH_TOKEN_FILEPATH
        if account_id > 0:
            filepath = f"{conf.BUSR.ACCOUNT_ID}" + _AUTH_TOKEN_FILEPATH
        if not os.path.exists(filepath):
            refresh_auth_token(account_id=account_id)
        with open(filepath, "r") as f:
            _AUTH_TOKEN[account_id] = json.load(f)
    return _AUTH_TOKEN[account_id]


def get_cookies_with_auth(account_id: int = conf.BUSR.ACCOUNT_ID) -> dict:
    """Get cookies for BUSR API."""
    return get_auth_data(account_id)


def get_balance(
    log: bool = False,
    return_rollover_amount: bool = False,
    scraper=None,
    account_id: int = conf.BUSR.ACCOUNT_ID,
) -> float:
    """Get the balance."""
    if not scraper:
        scraper = get_scraper(auth=True, account_id=account_id)
    if return_rollover_amount:
        return get_rollover_remaining(scraper=scraper, account_id=account_id)
    if not _AUTH_TOKEN.get(account_id) or not _AUTH_TOKEN.get(account_id).get("XSRF-TOKEN"):
        return 0
    try:
        resp = requests.get(
            WEBSITE_URL,
            cookies=get_cookies_with_auth(account_id=account_id),
            headers=scraper.headers,
            proxies=conf.BUSR.PROXY.get_dict(conf.BUSR.USE_BET_PROXY),
            verify=not conf.BUSR.USE_BET_PROXY,
        )
    except Exception as e:
        logger.error(red(f"Failed to get balance {e}"))
    if resp.status_code != 200:
        logger.error(red(f"Bad Request: {resp.status_code} - {resp.reason} - {resp.text[:200]}"))
        return 0

    info = _parse_balance_data(resp.text)
    return float(info.get("customer_val", 0)) + float(info.get("free_play_val", 0))


def get_rollover_remaining(scraper=None, account_id: int = conf.BUSR.ACCOUNT_ID) -> float:
    """Get the roll over amount.

    {"player":{"currentRollover":0,"totalRollover":0,"rolloverPercentage":0}}
    """
    time.sleep(0.2)
    if not scraper:
        scraper = get_scraper(auth=True, account_id=account_id)
    if not _AUTH_TOKEN.get(account_id) or not _AUTH_TOKEN.get(account_id).get("sid"):
        return 0
    try:
        resp = requests.get(
            ROLLOVER_URL,
            headers=scraper.headers,
            cookies=get_cookies_with_auth(account_id=account_id),
            proxies=conf.BUSR.PROXY.get_dict(conf.BUSR.USE_BET_PROXY),
            verify=not conf.BUSR.USE_BET_PROXY,
        )
    except Exception as e:
        logger.error(red(f"Failed to get rollover: {e}"))
        return 0
    if resp.status_code != 200:
        logger.error(f"Failed to get rollover. Bad Request: {resp.status_code} - {resp.reason} - {resp.text[:200]}")
        return 0
    data = resp.json().get("player", {})
    return data.get("totalRollover", 0) - data.get("currentRollover", 0)


def _parse_balance_data(html_text: str) -> dict:
    soup = BeautifulSoup(html_text, 'html.parser')
    script_tag = soup.find('script', text=re.compile('_cio\.identify'))
    if script_tag:
        script_content = script_tag.string
        # Use regex to extract the JavaScript object
        match = re.search(r"_cio\.identify\(({.*?})\);", script_content, re.DOTALL)
        if match:
            fixed_json_str = (
                match.group(1)
                .replace(" ", "")
                .replace('\n', '"')
                .replace("'", '"')
                .replace(':', '":')
                .replace('""', '"')
                .replace("$", "")
            )
            print(fixed_json_str)
            try:
                # Convert the JSON string to a Python dictionary
                return json.loads(fixed_json_str)
            except json.JSONDecodeError as e:
                logger.info(f"JSON decoding error: {e}")
                return {}
        else:
            logger.info("Data not found in the script tag.")
    else:
        logger.info("Script tag containing _cio.identify not found.")

    return {}


def parse_cookies(cookie_str: str) -> dict:
    cookie_dict = {}
    for cookie in cookie_str.split("; "):
        key, value = cookie.split("=", 1)
        if key in GOOD_COOKIES:
            cookie_dict[key] = value
    return cookie_dict


def update_auth(auth_cookie_str: str):
    """Split cookie str for auth tokens and save."""
    clear_auth_token()
    auth_data = parse_cookies(auth_cookie_str)
    with open(f"{conf.BUSR.ACCOUNT_ID}" + _AUTH_TOKEN_FILEPATH, "w") as f:
        json.dump(auth_data, f, indent=4)
    logger.info("New auth data:")
    for k, v in auth_data.items():
        logger.info(f"{k}: {v}")


def get_scraper(
    auth: bool = False,
    add_time: bool = True,
    account_id: int = conf.BUSR.ACCOUNT_ID,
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
    print(get_balance(return_rollover_amount=True))


