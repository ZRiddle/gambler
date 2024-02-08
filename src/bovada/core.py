import requests

from src import leagues

SITE_NAME = "Bovada"
DATE_FMT = "%Y-%m-%dT%H:%M:%S"  # TODO - move to const

WEBSITE_URL = "https://www.bovada.lv/sports{}"
BASE_URL = "https://www.bovada.lv/services/sports/event/coupon/events/A/description/{}?marketFilterId=def&preMatchOnly=true&eventsLimit=6000&lang=en"
EVENT_URL = "https://www.bovada.lv/services/sports/event/coupon/events/A/description/{}?lang=en"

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


def get_event_data(web_url: str) -> dict:
    """Get lines for a specific event."""
    url = EVENT_URL.format(web_url.split("sports/")[-1])
    resp = requests.get(url, headers=HEADERS)
    if resp.status_code != 200:
        raise Exception(f"Failed to get event lines for {url}")
    return resp.json()

