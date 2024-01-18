from datetime import datetime
from typing import List

import requests

from src import const
from src.betting_data import BettingData
from src import leagues
from src.websites.core import SiteBaseClass

SITE_NAME = "bovada"
DATE_FMT = "%Y-%m-%d %H:%M:%S"  # TODO - move to const

BASE_URL = "https://www.bovada.lv/services/sports/event/coupon/events/A/description/{}?marketFilterId=def&preMatchOnly=true&eventsLimit=5000&lang=en"

URL_PARAMS = {
    leagues.COLLEGE_BASKETBALL: ["basketball", "college-basketball"],
    leagues.POLITICS: ["politics", "us-politics"],
    leagues.NHL: ["hockey"],
    leagues.MMA: ["ufc-mma"],
    leagues.ESPORTS: ["esports"],
    leagues.LEAGUE_OF_LEGENDS: ["esports", "league-of-legends"],
}


HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/75.0.3770.142 Safari/537.36",
    "Dnt": "1",
    "Gsetting": "bolnasite",
}


def _normalize_market_desc(market: str) -> str:
    if market == "Fight Winner":
        return "MoneyLine"
    return market


def _parse_json_data(json_data: dict, league: str) -> List[dict]:
    output = []

    for group in json_data:
        for event in group["events"]:
            for market in event["displayGroups"][0]["markets"]:
                for line in market["outcomes"][:const.TOP_N_ROWS]:
                    new_line = {
                        "league": league,
                        "event": event["description"],
                        "market": _normalize_market_desc(market["description"]),
                        "line": line["description"],
                        "value": line["price"].get("handicap", None),
                        "odds": line["price"]["american"],
                        "last_modified": datetime.fromtimestamp(event["lastModified"] / 1000).strftime(DATE_FMT),
                        "start_time": datetime.fromtimestamp(event["startTime"] / 1000).strftime(DATE_FMT),

                        "group_id": group["path"][0]["id"],
                        "event_id": event["id"],
                        "line_id": line["id"],
                    }
                    output.append(new_line)

    return output


def _get_url(league: str):
    url_params = URL_PARAMS[league]
    return BASE_URL.format("/".join(url_params))


class Bovada(SiteBaseClass):
    def __init__(self):
        super().__init__(SITE_NAME)

    def fetch_data(self, league: str) -> List[BettingData]:
        url = _get_url(league)
        resp = requests.get(url, headers=HEADERS)

        if not resp.ok:
            # TODO handle errors
            print(f"Response Not okay: {resp.reason}")
            pass

        json_data = resp.json()
        parsed_data = _parse_json_data(json_data, league)
        data = [BettingData.from_dict(res) for res in parsed_data]
        self.data = data
        return data

"""
# Betting
URL = "https://services.bovada.lv/services/sports/bet/betslip"
PAYLOAD = {
    "device":"DESKTOP",
    "channel":"WEB_BS",
    "selections":{
    "selection":[
        {"outcomeId":"1522846193","id":0,"system":"A",
        "priceId":"15546547819","oddsFormat":"AMERICAN"
        }
    ]},
    "groups":
        {"group":[
            {"id":0,"type":"STRAIGHT",
            "groupSelections":[{"groupSelection":[{"selectionId":0,"order":0,"isBanker":false}]}]}]},
            "bets":{"bet":[{"betGroups":{"groupId":[0]},"betType":"SINGLE","isBox":false,"oddsFormat":"AMERICAN","specifyingRisk":true,"stakePerLine":100}
    ]}}

headers={
    "Authorization": "Bearer",
    "Dnt": "1",
    "Traceid": "",
    "X-Channel": "desktop",
    "X-Session-Id": "Bearer ",
},
cookies={
"""

