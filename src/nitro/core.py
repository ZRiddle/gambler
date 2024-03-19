import datetime as dt
import json
import logging
import os
import grequests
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
DATE_FMT = "%Y-%m-%dT%H:%M:%S"  # TODO - move to const

# EVENTS_URL = https://iframe.betwhale.ag/api/bettingfeed/prematch/events?LangCode=en-US
EVENTS_URL = "https://ultraplay.nitrobetting.eu/api/bettingfeed/prematch/events?LangCode=en-US"
# TOURNAMENT_URL = "https://iframe.betwhale.ag/api/bettingfeed/preview/markets/bytournament?LangCode=en-US&TournamentId={}"
TOURNAMENT_URL = "https://ultraplay.nitrobetting.eu/api/bettingfeed/preview/markets/bytournament?LangCode=en-US&TournamentId={}"
GAME_URL = "https://ultraplay.nitrobetting.eu/api/bettingfeed/alternative/markets?LangCode=en-US&MatchIds={}"
SINGLE_EVENT_URL = "https://ultraplay.nitrobetting.eu/sport/{sport_name}/{tournament_name}-{tournament_id}/match/{home_team}-{away_team}-{event_id}"
TRANSACTION_HISTORY_URL = "https://ultraplay.nitrobetting.eu/api/betplacementhistory/settledbets?from={from_date}&to={to_date}&sportId=&%20%20%20%20%20%20%20%20%20%20%20%20languageCode=en-US"
BALANCE_URL = "https://ultraplay.nitrobetting.eu/api/account/getcurrentbalance"
BALANCE_AND_BONUS_URL = "https://play.nitrobetting.eu/rest/user/account-balances-and-bonuses"
REFRESH_AUTH_URL = "https://play.nitrobetting.eu/rest/user/refresh-authentication"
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
_AUTH_TOKEN_FILEPATH = ".nitro_auth_token"
_AUTH_TIME_FILEPATH = ".nitro_auth_time"
_AUTH_DATA = None


class RequestManager:
    """Requests manager for Nitro.

    This will handle the requests and auth token.
    After some requests, we need to check if the auth token has been updated.
    """


def refresh_auth() -> bool:
    """Keep current auth token alive.

    Usually extends the expiration time by 6h.
    Actually it seems to
    """
    # Only refresh if auth is about to expire (within an hour)
    if os.path.exists(_AUTH_TIME_FILEPATH):
        with open(_AUTH_TIME_FILEPATH, "r") as f:
            auth_good_until = int(f.read())
        if auth_good_until > dt.datetime.now(dt.timezone.utc).timestamp() * 1000 - 60*60*1000:
            return True

    resp = requests.post(REFRESH_AUTH_URL, json={}, headers=HEADERS, cookies=get_cookies_with_auth())
    if resp.status_code != 200:
        logger.error(f"Failed to refresh auth token: {resp.status_code} - {resp.text}")
        return False
    data = resp.json()
    if data.get("status") != "SUCCESS":
        logger.error(red(f"Failed to refresh auth token: {data}"))
        return False
    auth_good_until = data.get("expiration")  # timestamp like: 1710720523000 and is UTC time
    with open(_AUTH_TIME_FILEPATH, "w") as f:
        f.write(str(auth_good_until))
    logger.info(
        f"✅  Auth token refreshed - good until {dt.datetime.fromtimestamp(auth_good_until / 1000, dt.timezone.utc)}"
    )
    return True


def refresh_auth_if_bad():
    logger.info("Checking Nitro auth token")
    resp = requests.get(BALANCE_URL, headers=HEADERS, cookies=get_cookies_with_auth())
    if resp.status_code != 200:
        logger.info(f"❌  Auth token expired! {resp.status_code} - {resp.text} - {resp.reason}")
        return
    logger.info("✅  Auth token is good")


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
    data["activeLocale"] = "en"
    data["activeAccountRole"] = "MAIN"
    data["SERVERID"] = "N1"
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


def get_balance(log: bool = False, in_dollars: bool = True) -> float:
    """Get the balance.

    resp: {
        "RealBalance": 0.432,
        "SportBonusBalance": 0.0,
        "CasinoBonusBalance": 0.0,
        "TotalBalance": 0.432
    }
    """
    resp = requests.get(BALANCE_AND_BONUS_URL, headers=HEADERS, cookies=get_cookies_with_auth())
    if resp.status_code != 200:
        logger.error(f"Bad Request: {resp.status_code} - {resp.text[:1000]} - {resp.reason}")
        return 0
    try:
        mbtc_amount = float(resp.json()["accountBalanceList"][0]["balance"]["amount"])
        if in_dollars:
            return mbtc_to_dollar(mbtc_amount)
        return mbtc_amount
    except:
        logger.error(red(f"Failed to parse balance: {resp.text}"))
        return 0


if __name__ == "__main__":
    print(get_balance())
