import datetime as dt
import json
import logging
import os

import grequests
import cloudscraper
import requests
import cachetools.func

from src import global_config as conf
from src.bet.utils import red

# Setup Logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

formatter = logging.Formatter(
    '%(asctime)s \x1b[34m[Nitro]\x1b[0m     %(message)s',
    datefmt='[%H:%M:%S]'
)

stream_handler = logging.StreamHandler()
stream_handler.setLevel(logging.DEBUG)
stream_handler.setFormatter(formatter)
logger.addHandler(stream_handler)

SITE_NAME = "Nitro"

EVENTS_URL = "https://ultraplay.nitrobetting.eu/api/bettingfeed/prematch/events?LangCode=en-US"
TOURNAMENT_URL = "https://ultraplay.nitrobetting.eu/api/bettingfeed/preview/markets/bytournament?LangCode=en-US&TournamentId={}"
GAME_URL = "https://ultraplay.nitrobetting.eu/api/bettingfeed/alternative/markets?LangCode=en-US&MatchIds={}"
SINGLE_EVENT_URL = "https://ultraplay.nitrobetting.eu/sport/{sport_name}/{tournament_name}-{tournament_id}/match/{home_team}-{away_team}-{event_id}"
TRANSACTION_HISTORY_URL = "https://ultraplay.nitrobetting.eu/api/betplacementhistory/settledbets?from={from_date}&to={to_date}&sportId=&%20%20%20%20%20%20%20%20%20%20%20%20languageCode=en-US"
DECLINED_BETS_URL = "https://ultraplay.nitrobetting.eu/api/profile/history/getdeclinedbetshistory?from={from_date}&to={to_date}"
PENDING_BETS_URL = "https://ultraplay.nitrobetting.eu/api/betplacementhistory/pendingbets?languageCode=en-US"
BALANCE_URL = "https://ultraplay.nitrobetting.eu/api/account/getcurrentbalance"
BALANCE_AND_BONUS_URL = "https://play.nitrobetting.eu/rest/user/account-balances-and-bonuses"
REFRESH_AUTH_URL = "https://play.nitrobetting.eu/rest/user/refresh-authentication"
MAX_BET_URL = "https://ultraplay.nitrobetting.eu/api/betslip/maxbet"
BETSLIP_URL = "https://ultraplay.nitrobetting.eu/api/betslip/place"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Encoding": "gzip, deflate, br, zstd",
    "Accept-Language": "en-US,en;q=0.9",
    "Dnt": "1",
    "Gsetting": "bolnasite",
}

NITRO_USERNAME = "NITRO_USERNAME"
NITRO_PASSWORD = "NITRO_PASSWORD"

# Need `ASP.NET_SessionId` for everything
# Need `amplitude_id` for betting
# Need `nano_player` for balance
from src.const import token_path
_AUTH_TOKEN_FILEPATH = token_path("nitro")
_AUTH_DATA = None


def clear_auth_token():
    """Clear auth token."""
    global _AUTH_DATA
    _AUTH_DATA = None


def refresh_auth_if_bad(force: bool = False) -> bool:
    """Keep current auth token alive.

    Usually extends the expiration time by 6h.
    Actually it seems to
    """
    logger.info("Checking Nitro auth token")
    scraper = get_scraper(auth=True)
    resp = scraper.post(REFRESH_AUTH_URL, json={})
    if resp.status_code != 200:
        logger.error(f"❌  Failed to refresh auth token: {resp.status_code} - {resp.text}")
        return False
    data = resp.json()
    if data.get("status") != "SUCCESS":
        logger.error(red(f"❌  Failed to refresh auth token: {data}"))
        return False
    auth_good_until = data.get("expiration")  # timestamp like: 1710720523000 and is UTC time
    # Update `nano_player` header from response
    nano_player = resp.headers.get("set-cookie").split("nano_player=")[1].split(";")[0]
    update_auth_token("nano_player", nano_player)

    logger.info(
        f"✅  Auth token refreshed - good until {dt.datetime.fromtimestamp(auth_good_until / 1000, dt.timezone.utc)}"
    )
    return True


def update_auth_token(name: str, value: str):
    """Read auth data and update a value."""
    if not conf.Nitro.IS_ACTIVE:
        return
    clear_auth_token()
    with open(_AUTH_TOKEN_FILEPATH, "r") as f:
        auth_data = json.load(f)
    auth_data[name] = value
    with open(_AUTH_TOKEN_FILEPATH, "w") as f:
        json.dump(auth_data, f, indent=4)
    logger.info(f"Updated {name}")


def get_auth_data() -> dict:
    """Get Nitro auth token."""
    global _AUTH_DATA
    if _AUTH_DATA is None:
        if not os.path.exists(_AUTH_TOKEN_FILEPATH):
            raise ValueError(f"Auth token file not found: {_AUTH_TOKEN_FILEPATH}")
        with open(_AUTH_TOKEN_FILEPATH, "r") as f:
            _AUTH_DATA = json.load(f)
    return _AUTH_DATA


def get_cookies_with_auth() -> dict:
    """Get cookies for Nitro API."""
    data = {k: v for k, v in get_auth_data().items()}
    data["_device_type"] = "desktop"
    data["activeLocale"] = "en"
    data["SERVERID"] = "N1"
    data["activeAccountRole"] = "MAIN"
    data["language"] = "en-US"
    data["viewformat"] = "american"
    data["oddformat"] = "american"
    data["search"] = ""
    data["oddschangepolicy"] = "1"
    return data


def dollar_to_mbtc(amount: float = 1) -> float:
    """Convert USD to mBTC."""
    return round(amount / get_mbtc_price(), 5)


def mbtc_to_dollar(amount: float = 1) -> float:
    """Convert mBTC to USD."""
    return round(amount * get_mbtc_price(), 2)


@cachetools.func.ttl_cache(maxsize=conf.CACHE_MAX_SIZE, ttl=60*60)
def get_mbtc_price() -> float:
    """Get the current BTC price."""
    url = "https://api.coindesk.com/v1/bpi/currentprice.json"
    resp = requests.get(url)
    if resp.status_code != 200:
        logger.error(red(f"Failed to get BTC price: {resp.status_code} - {resp.text}"))
        return 60  # Default BTC price, 60k
    try:
        return round(float(resp.json()["bpi"]["USD"]["rate"].replace(",", "")) / 1000, 2)
    except:
        logger.error(red(f"Failed to parse BTC price: {resp.text}"))
        return 60  # Default BTC price, 60k


def get_balance(
    scraper=None,
    return_rollover_amount: bool = False,
    log: bool = False,
    in_dollars: bool = True,
    account_id: int = 0,
) -> float:
    """Get the balance.

    resp: {
        "activeOfferList": [],
        "activeBonusList": [],
        "accountBalanceList": [
            {
                "role": "MAIN",
                "balance": {
                    "currencyCode": "mBTC",
                    "fractionalDigits": 5,
                    "amount": 0.37613
                }
            }
        ]
    }
    """
    if not conf.Nitro.IS_ACTIVE:
        return 0
    if scraper is None:
        scraper = get_scraper(auth=True)
    resp = scraper.get(BALANCE_AND_BONUS_URL)
    if resp.status_code != 200:
        logger.error(f"Bad Request: {resp.status_code} - {resp.text[:1000]} - {resp.reason}")
        return 0
    if return_rollover_amount:
        if resp.json().get("activeBonusList"):
            return (
                float(resp.json()["activeBonusList"][0]["rolloverAmount"])
                - float(resp.json()["activeBonusList"][0]["rolloverReached"])
            )
        return 0
    try:
        mbtc_amount = float(resp.json()["accountBalanceList"][0]["balance"]["amount"])
        if in_dollars:
            return mbtc_to_dollar(mbtc_amount)
        return mbtc_amount
    except:
        logger.error(red(f"Failed to parse balance: {resp.text}"))
        return 0


def get_scraper(
    auth: bool = False,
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
    scraper.headers["Dnt"] = "1"
    scraper.headers["Gsetting"] = "bolnasite"
    if auth:
        auth_data = get_cookies_with_auth()
        # Add cookies to cloudscraper
        for name, value in auth_data.items():
            scraper.cookies.set_cookie(requests.cookies.create_cookie(name=name, value=str(value)))
    return scraper


if __name__ == "__main__":
    print(get_balance())
    # print(refresh_auth_if_bad())
