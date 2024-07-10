import datetime as dt
import json
import logging
import os

import grequests
import cloudscraper
import requests

from src import global_config as conf
from src.bet import auth, browsers
from src.bet.utils import red

# Setup Logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

formatter = logging.Formatter(
    '%(asctime)s \x1b[34m[BetWhale]\x1b[0m  %(message)s',
    datefmt='[%H:%M:%S]'
)

stream_handler = logging.StreamHandler()
stream_handler.setLevel(logging.DEBUG)
stream_handler.setFormatter(formatter)
logger.addHandler(stream_handler)

SITE_NAME = "BetWhale"

EVENTS_URL = "https://frame.betwhale.ag/api/bettingfeed/prematch/events?LangCode=en-US"
TOURNAMENT_URL = "https://frame.betwhale.ag/api/bettingfeed/preview/markets/bytournament?LangCode=en-US&TournamentId={}"
SINGLE_EVENT_URL = "https://frame.betwhale.ag/sport/{sport_name}/{category}/{tournament_name}-{tournament_id}/match/{home_team}-{away_team}-{event_id}"
GAME_URL = "https://frame.betwhale.ag/api/bettingfeed/alternative/markets?LangCode=en-US&MatchIds={}"
BALANCE_URL = "https://wwa.betwhale.ag/7/api/v2/Document/GetClientBalance"
MAX_BET_URL = "https://frame.betwhale.ag/api/betslip/maxbet"
BETSLIP_URL = "https://frame.betwhale.ag/api/betslip/place"
TRANSACTION_HISTORY_URL = "https://frame.betwhale.ag/api/betplacementhistory/settledbets?from={from_date}T06:00:00.000Z&to={to_date}T05:59:59.999Z&sportId=&%20%20%20%20%20%20%20%20%20%20%20%20languageCode=en-US"
PROLONG_TOKEN_URL = "https://upp.betwhale.ag/ProlongateToken"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Encoding": "gzip, deflate, br, zstd",
    "Accept-Language": "en-US,en;q=0.9",
    "Dnt": "1",
    "Host": "wwa.betwhale.ag",
    "Origin": "https://betwhale.ag",
    "Referer": "https://betwhale.ag/",
    "Gsetting": "bolnasite",
    "Sec-Fetch-Dest": "empty",
    "Sec-Fetch-Mode": "cors",
    "Sec-Fetch-Site": "same-origin",
    "Sec-Ch-Ua": '"Not/A)Brand";v="8", "Chromium";v="126", "Google Chrome";v="126"',
    "Sec-Ch-Ua-Mobile": "?0",
    "Sec-Ch-Ua-Platform": "\"macOS\"",
}

BETWHALE_USERNAME = "BETWHALE_USERNAME"
BETWHALE_PASSWORD = "BETWHALE_PASSWORD"
_AUTH_TOKEN_FILEPATH = ".betwhale_auth_token"
_AUTH_DATA = None


def clear_auth_token():
    """Clear auth token."""
    global _AUTH_DATA
    _AUTH_DATA = None


def update_auth_token(auth_token: str):
    """Read auth data and update '.ASPXAUTH'."""
    clear_auth_token()
    with open(_AUTH_TOKEN_FILEPATH, "r") as f:
        auth_data = json.load(f)
    auth_data[".ASPXAUTH"] = auth_token
    with open(_AUTH_TOKEN_FILEPATH, "w") as f:
        json.dump(auth_data, f, indent=4)
    logger.info(f"Updated '.ASPXAUTH'")


def refresh_auth_if_bad(force: bool = False):
    """Refresh auth token if it's bad."""
    clear_auth_token()
    logger.info("Checking BetWhale auth token")
    scraper = get_scraper()
    resp = scraper.post(
        BALANCE_URL,
        json=get_balance_payload(),
        # headers=HEADERS,
        proxies=conf.BetWhale.PROXY.get_dict(conf.BetWhale.USE_BET_PROXY),
    )
    if resp.status_code != 200 or force:
        logger.info(f"❌  Auth token expired! {resp.status_code} - {resp.text} - {resp.reason}")
        authb = auth.AuthBackend(
            site=SITE_NAME.lower(),
            username=os.environ[BETWHALE_USERNAME],
            password=os.environ[BETWHALE_PASSWORD],
        )
        driver = browsers.get_browser(headless=True)
        driver = authb.authenticate_agent(driver)
        driver.quit()
        clear_auth_token()
        return

    logger.info("✅  Auth token is good")
    return


def get_auth_data() -> dict:
    """Get auth token."""
    global _AUTH_DATA
    if _AUTH_DATA is None:
        if not os.path.exists(_AUTH_TOKEN_FILEPATH):
            raise ValueError(f"Auth token file not found: {_AUTH_TOKEN_FILEPATH}")
        with open(_AUTH_TOKEN_FILEPATH, "r") as f:
            _AUTH_DATA = json.load(f)
    return _AUTH_DATA


def get_cookies_with_auth() -> dict:
    """Get cookies for API."""
    data = {k: v for k, v in get_auth_data().items()}
    data["_device_type"] = "mobile"
    data["activeLocale"] = "en"
    data["SERVERID"] = "N1"
    data["activeAccountRole"] = "MAIN"
    data["language"] = "en-US"
    data["viewformat"] = "american"
    data["oddformat"] = "american"
    data["search"] = ""
    data["oddschangepolicy"] = "1"
    data["timezone"] = "-6"
    return data


def get_balance(
    scraper=None,
    return_rollover_amount: bool = False,
    account_id: int = 0,
) -> float:
    """Get the balance.

    resp: {
        "CurrencyId": "USD",
        "AvailableBalance": 0.0,
        "RemainingWagerAmount": 22511.9000,
        "Balances": [
            {
                "TypeId": 1,
                "Balance": 0.0
            },
            {
                "TypeId": 12,
                "Balance": 2251.19
            }
        ],
        "ResponseCode": 0,
        "InterruptionCode": 0,
        "Description": null,
        "ResponseObject": null,
        "TraceId": null
    }
    """
    if scraper is None:
        scraper = get_scraper()
    resp = scraper.post(
        BALANCE_URL,
        json=get_balance_payload(),
        # headers=HEADERS,
        proxies=conf.BetWhale.PROXY.get_dict(conf.BetWhale.USE_BET_PROXY),
    )
    if resp.status_code != 200:
        logger.error(red(f"Failed to get balance: {resp.status_code} - {resp.text} - {resp.reason}"))
        return 0
    try:
        if return_rollover_amount:
            return float(resp.json()["RemainingWagerAmount"] or 0)
        amount = sum([x["Balance"] for x in resp.json()["Balances"]])
        return amount
    except:
        logger.error(red(f"Failed to parse balance: {resp.text}"))
        return 0


def get_balance_payload():
    auth_data = get_auth_data()
    return {
        "ClientId": auth_data["ClientId"],
        "PartnerId": auth_data["PartnerId"],
        "RequestData": "{\"CurrencyId\":\"USD\"}",
        "Token": auth_data["Token"],
    }


def get_prolong_auth_payload():
    auth_data = get_auth_data()
    return {"token": auth_data["Token"]}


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
    scraper.headers["Host"] = "wwa.betwhale.ag"
    scraper.headers["Origin"] = "https://betwhale.ag"
    scraper.headers["Referer"] = "https://betwhale.ag/"
    scraper.headers["Gsetting"] = "bolnasite"
    scraper.headers["Priority"] = "u=1, i"
    scraper.headers["If-Modified-Since"] = dt.datetime.now().strftime("%a, %d %b %Y %H:%M:%S %Z")
    scraper.headers["If-None-Match"] = "3194ad36-4867-429c-a954-da0a22de8347"

    if auth:
        auth_data = get_cookies_with_auth()
        # Add cookies to cloudscraper
        for name, value in auth_data.items():
            scraper.cookies.set_cookie(requests.cookies.create_cookie(name=name, value=str(value)))

    _ = scraper.get("https://betwhale.ag/bets/sports")
    return scraper


if __name__ == "__main__":
    print(get_balance())
