import os
import requests

from src import leagues
from src.bet import logger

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
TRANSACTION_HISTORY_URL = "https://services.bovada.lv/services/transaction-group/v1/profiles/{token}/transactions?createdAtFrom={date_filter}&size=30&categoryPrefix=BGS-SB,%20BGS-DST&categoryPrefixExclusion=BN-LK-CA,BN-ULK-CA&outcome=&scroll=&language=en&summary=true"

URL_PARAMS = {
    leagues.POLITICS: ["politics", "us-politics"],
    # Sports
    leagues.Sport.BASEBALL: ["baseball"],
    leagues.Sport.BASKETBALL: ["basketball"],
    leagues.Sport.BOXING: ["boxing"],
    leagues.Sport.CRICKET: ["cricket"],
    leagues.Sport.DARTS: ["darts"],
    leagues.Sport.ESPORTS: ["esports"],
    leagues.Sport.FOOTBALL: ["football"],
    leagues.Sport.HANDBALL: ["handball"],
    leagues.Sport.HOCKEY: ["hockey"],
    leagues.Sport.MMA: ["ufc-mma"],
    leagues.Sport.RUGBY_UNION: ["rugby-union"],
    leagues.Sport.SOCCER: ["soccer"],
    leagues.Sport.SNOOKER: ["snooker"],
    leagues.Sport.TENNIS: ["tennis"],
    leagues.Sport.TABLE_TENNIS: ["table-tennis"],
    leagues.Sport.VOLLEYBALL: ["volleyball"],
}


HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/75.0.3770.142 Safari/537.36",
    "Dnt": "1",
    "Gsetting": "bolnasite",
}

BOVADA_AUTH_TOKEN = "BOVADA_AUTH_TOKEN"


def get_auth_token() -> str:
    """Get Bovada auth token."""
    # TODO - figure out how to refresh token programatically
    return os.environ[BOVADA_AUTH_TOKEN]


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
    return {"sid": get_auth_token()}


def get_event_data(web_url: str) -> list:
    """Get lines for a specific event."""
    url = EVENT_URL.format(web_url.split("sports/")[-1])
    resp = requests.get(url, headers=HEADERS)
    if resp.status_code != 200:
        logger.error(f"Failed ({resp.reason}) to get event lines for {url}")
        return []
    return resp.json()
