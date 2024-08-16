import os
import datetime as dt
import logging
import requests

from src.bet import auth, browsers
from src import leagues
from src import global_config as conf
from src.bet.utils import red
from src.utils import auth as auth_utils
from src.utils.scraper import CustomCloudScraper

# Setup Logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)


formatter = logging.Formatter(
    '%(asctime)s \x1b[34m[EveryGame]\x1b[0m %(message)s',
    datefmt='[%H:%M:%S]'
)

stream_handler = logging.StreamHandler()
stream_handler.setLevel(logging.DEBUG)
stream_handler.setFormatter(formatter)
logger.addHandler(stream_handler)

SITE_NAME = "EveryGame"

BASE_URL = "https://sports.everygame.eu"
BALANCE_URL = "https://sports.everygame.eu/en/Account/GetBalance?_=1708044483345"
BETSLIP_CLEAR_URL = "https://sports.everygame.eu/en/BetSlip/Clear"
BETSLIP_ADD_URL = "https://sports.everygame.eu/en/BetSlip/Add/{}"
BETSLIP_ACCEPT_URL = "https://sports.everygame.eu/en/BetSlip/AcceptAll"
BETSLIP_URL = "https://sports.everygame.eu/en/BetSlip/PlaceBets"
BETSLIP_SET_STAKE_URL = "https://sports.everygame.eu/en/BetSlip/SetStake/2"
TXN_HISTORY_URL = "https://sports.everygame.eu/en/History?_=1708124757087"
PARTIAL_TXN_HISTORY_URL = "https://sports.everygame.eu/en/History/SportsBets?_=1708124757087"


HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/75.0.3770.142 Safari/537.36",
    "Dnt": "1",
    "Utc-Offset": "0",
    "Gmt-Offset": "0",
}

SPORT_LOOKUP = {
    "American-Football": leagues.Sport.FOOTBALL,
    "Aussie-Rules": leagues.Sport.AUSSIE_RULES,
    "Baseball":  leagues.Sport.BASEBALL,
    "Basketball": leagues.Sport.BASKETBALL,
    "Boxing-UFC": leagues.Sport.MMA,
    "Cricket": leagues.Sport.CRICKET,
    "Darts": leagues.Sport.DARTS,
    "Esports":  leagues.Sport.ESPORTS,
    "Golf":  leagues.Sport.GOLF,
    "Handball":  leagues.Sport.HANDBALL,
    "Ice-Hockey":  leagues.Sport.HOCKEY,
    "Rugby":  leagues.Sport.RUGBY_UNION,
    "Rugby-Union":  leagues.Sport.RUGBY_UNION,
    "Snooker":  leagues.Sport.SNOOKER,
    "Soccer":  leagues.Sport.SOCCER,
    "Tennis":  leagues.Sport.TENNIS,
    "Table-Tennis": leagues.Sport.TABLE_TENNIS,
    "Volleyball":  leagues.Sport.VOLLEYBALL,
}

_BAD_LEAGUES = [
  "props",
  "divisions",
  "conferences",
  "specials",
  "outrights",
  "mlb series",
  "series betting",
  "series prices",
  "nfl futures",
  "draft",
  "player awards",
  "wager and win",
  "extra winnings",
]


def is_bad_league(league_name: str) -> bool:
    for match in _BAD_LEAGUES:
        if match.lower() in league_name.lower():
            return True
    return False


async def refresh_auth_if_bad(force: bool = False, account_id: int = conf.EveryGame.ACCOUNT_ID):
    """Refresh auth token if it's bad."""
    auth_utils.clear_auth_data(SITE_NAME, account_id)
    logger.info("Checking EveryGame auth token")
    resp = requests.get(
        BALANCE_URL,
        headers=HEADERS,
        cookies=get_cookies_with_auth(account_id=account_id),
        proxies=conf.EveryGame.PROXY.get_dict(conf.EveryGame.USE_BET_PROXY),
    )
    if resp.status_code != 200:
        logger.info(f"Bad Request: {resp.status_code} - {resp.text[:100]} - {resp.reason}")
        return
    if resp.json() == "logged-out" or force:
        logger.info(f"❌  Auth token expired!")
        if not force:
            return
        # authb = auth.AuthBackend(
        #     site=SITE_NAME.lower(),
        #     username=os.environ[EVERYGAME_USERNAME],
        #     password=os.environ[EVERYGAME_PASSWORD],
        # )
        # driver = browsers.get_browser(headless=False, proxy=conf.EveryGame.USE_BET_PROXY)
        # driver = authb.authenticate_agent(driver)
        # driver.quit()
        return
    logger.info("✅  Auth token is good")


def update_auth_token(auth_token: str, account_id: int = conf.EveryGame.ACCOUNT_ID):
    """Overwrite auth token file."""
    auth_utils.clear_auth_data(SITE_NAME, account_id)
    auth_data = {".ASPXFORMSAUTH": auth_token}
    auth_utils.set_auth_data(SITE_NAME, account_id, auth_data)
    logger.info("New auth data:")
    for k, v in auth_data.items():
        logger.info(f"{k}: {v}")


def get_auth_token(account_id: int = conf.EveryGame.ACCOUNT_ID) -> str:
    """Get Bovada auth token."""
    return auth_utils.get_auth_data(SITE_NAME, account_id)[".ASPXFORMSAUTH"]


def get_cookies_with_auth(account_id: int = conf.EveryGame.ACCOUNT_ID) -> dict:
    """Get cookies for Bovada API."""
    return {".ASPXFORMSAUTH": get_auth_token(account_id)}


async def get_balance(
    log: bool = False,
    return_rollover_amount: bool = False,
    account_id: int = conf.EveryGame.ACCOUNT_ID,
) -> float:
    """Get the balance."""
    if return_rollover_amount:
        return 0  # TODO
    resp = requests.get(
        BALANCE_URL,
        headers=HEADERS,
        cookies=get_cookies_with_auth(account_id=account_id),
        proxies=conf.EveryGame.PROXY.get_dict(conf.EveryGame.USE_BET_PROXY),
    )
    if resp.status_code != 200:
        logger.error(f"Bad Request: {resp.status_code} - {resp.reason} - {resp.text[:100]}")
        return 0
    if log:
        logger.info(f"Balance: ${float(resp.json())}")
    try:
        return float(resp.json())
    except:
        logger.error(red(f"Failed to parse balance: {resp.text[:100]}"))
        return 0


def get_scraper(
    auth: bool = False,
    account_id: int = conf.EveryGame.ACCOUNT_ID,
    **kwargs
):
    """Get a cloudscraper."""
    scraper = CustomCloudScraper(base_headers=HEADERS, **kwargs)
    if auth:
        scraper.add_cookies(get_cookies_with_auth(account_id=account_id))

    return scraper
