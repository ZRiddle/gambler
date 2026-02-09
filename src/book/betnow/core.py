import datetime as dt
import json
import os
import logging

import cloudscraper
import requests
from src import leagues
from src.bet.utils import red

# Setup Logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)


formatter = logging.Formatter(
    '%(asctime)s \x1b[34m[BetNow]\x1b[0m    %(message)s',
    datefmt='[%H:%M:%S]'
)

stream_handler = logging.StreamHandler()
stream_handler.setLevel(logging.DEBUG)
stream_handler.setFormatter(formatter)
logger.addHandler(stream_handler)

SITE_NAME = "BetNow"

BASE_URL = "https://sports.everygame.eu"
MENU_URL = "https://www.betnow.eu/sportsbook/Leagues?betType=0&_=1711652867256"
EVENTS_URL = "https://www.betnow.eu/sportsbook/Lines?dd={rand1}.{rand2}&oddsType=0&device=desktop&{league_list}&_=1711655737534"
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

_BAD_LEAGUE_MATCHES = [
    "props", "divisions", "conferences", "team totals", "us politics", "nascar",
    "specials", "outrights", "mlb series", "mlb winning margin",
]

_AUTH_DATA = None
from src.const import token_path
_AUTH_TOKEN_FILEPATH = token_path("betnow")


def is_bad_league(league_name: str) -> bool:
    for match in _BAD_LEAGUE_MATCHES:
        if match.lower() in league_name.lower():
            return True
    return False


def clear_auth_data():
    """Clear the auth token."""
    global _AUTH_DATA
    _AUTH_DATA = None


def refresh_auth_if_bad(force: bool = False):
    """Refresh auth token if it's bad."""
    clear_auth_data()
    logger.info("Checking BetNow auth token")
    resp = requests.get(BALANCE_URL, headers=HEADERS)
    if resp.status_code != 200:
        logger.info(f"Bad Request: {resp.status_code} - {resp.text} - {resp.reason}")
        return
    if resp.json() == "logged-out":
        logger.info(f"❌  Auth token expired!")
        return
    logger.info("✅  Auth token is good")



def get_auth_data() -> str:
    """Get BetOnline auth token."""
    global _AUTH_DATA
    if _AUTH_DATA is None:
        if not os.path.exists(_AUTH_TOKEN_FILEPATH):
            raise ValueError(f"Auth token file does not exist: {_AUTH_TOKEN_FILEPATH}")
        with open(_AUTH_TOKEN_FILEPATH, "r") as f:
            _AUTH_DATA = json.load(f)
    return _AUTH_DATA


def get_balance(log: bool = False) -> float:
    """Get the balance."""
    resp = requests.get(BALANCE_URL, headers=HEADERS)
    if resp.status_code != 200:
        logger.error(f"Bad Request: {resp.status_code} - {resp.text} - {resp.reason}")
        return 0
    if log:
        logger.info(f"Balance: ${float(resp.json())}")
    try:
        return float(resp.json())
    except:
        logger.error(red(f"Failed to parse balance: {resp.text}"))
        return 0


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
    scraper.headers["gsetting"] = "bolnasite"
    scraper.headers["Dnt"] = "1"
    if auth:
        auth_data = get_auth_data()
        # Add cookies to cloudscraper
        for name, value in auth_data.items():
            scraper.cookies.set_cookie(requests.cookies.create_cookie(name=name, value=str(value)))
    if add_time:
        scraper.headers["Actual-time"] = str(int(dt.datetime.utcnow().replace(tzinfo=dt.timezone.utc).timestamp()*1000))
        scraper.headers["iso-time"] = dt.datetime.utcnow().isoformat()
        scraper.headers["Utc-time"] = f"{dt.datetime.utcnow().strftime('%a, %d %b %Y %H:%M:%S GMT')}"
        scraper.headers["Utc-Offset"] = f"0"
        scraper.headers["Gmt-Offset"] = f"0"
    return scraper
