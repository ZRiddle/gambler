from datetime import datetime
from typing import List, Union

import requests

from src import const
from src.betting_data import BettingData
from src import leagues
from src.websites import utils
from src.websites.core import SiteBaseClass

SITE_NAME = "bovada"
DATE_FMT = "%Y-%m-%dT%H:%M:%S"  # TODO - move to const

BASE_URL = "https://www.bovada.lv/services/sports/event/coupon/events/A/description/{}?marketFilterId=def&preMatchOnly=true&eventsLimit=5000&lang=en"

URL_PARAMS = {
    leagues.COLLEGE_BASKETBALL: ["basketball", "college-basketball"],
    leagues.POLITICS: ["politics", "us-politics"],
    leagues.NHL: ["hockey"],
    leagues.MMA: ["ufc-mma"],
    leagues.LEAGUE_OF_LEGENDS: ["esports", "league-of-legends"],
    leagues.AUSTRALIAN_OPEN: ["tennis", "australian-open"],
    # Sports
    leagues.Sport.BASKETBALL: ["basketball"],
    leagues.Sport.ESPORTS: ["esports"],
    leagues.Sport.FOOTBALL: ["football"],
    leagues.Sport.HOCKEY: ["hockey"],
    leagues.Sport.MMA: ["ufc-mma"],
    leagues.Sport.SOCCER: ["soccer"],
    leagues.Sport.TENNIS: ["tennis"],
}


HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/75.0.3770.142 Safari/537.36",
    "Dnt": "1",
    "Gsetting": "bolnasite",
}

_ESPORTS_NAME_MAP = {
    "Starcraft": leagues.STARCRAFT2,
    "League Of Legends": leagues.LEAGUE_OF_LEGENDS,
    "Counter-Strike 2": leagues.COUNTER_STRIKE,
    "Dota 2": leagues.DOTA2,
}


def _normalize_market_desc(market: str) -> str:
    if market == "Fight Winner":
        return "MoneyLine"
    elif market == "Game Spread":
        return "Point Spread"
    return market


def _clean_league(league: str) -> str:
    return _ESPORTS_NAME_MAP.get(league, league)


def _parse_json_data(json_data: dict, league: Union[str, leagues.Sport]) -> List[dict]:
    output = []
    league_fixed = league

    for group in json_data:
        if league == leagues.Sport.ESPORTS:
            # Override the league
            league_fixed = [row["description"] for row in group["path"] if row["type"] == "COMPETITION"][0]
            league_fixed = _clean_league(league_fixed)
        for event in group["events"]:
            for market in event["displayGroups"][0]["markets"]:
                for line in market["outcomes"][:const.TOP_N_ROWS]:
                    event_name = event["description"]
                    line_name = line["description"]
                    if league in leagues.ESPORTS_LEAGUES:
                        event_name = utils.clean_esports_name(event_name)
                        line_name = utils.clean_esports_name(line_name)
                    handicap2 = line["price"].get("handicap2", "")
                    if handicap2:
                        handicap = line["price"].get("handicap", "") + ", " + handicap2
                    else:
                        handicap = line["price"].get("handicap", "")

                    new_line = {
                        "league": league_fixed,
                        "event": event_name,
                        "market": _normalize_market_desc(market["description"]),
                        "line": line_name,
                        "value": handicap,
                        "odds": line["price"]["american"],
                        "last_modified": datetime.fromtimestamp(event["lastModified"] / 1000).strftime(DATE_FMT),
                        "start_time": datetime.fromtimestamp(event["startTime"] / 1000).strftime(DATE_FMT),

                        "group_id": group["path"][0]["id"],
                        "event_id": event["id"],
                        "line_id": line["id"],
                    }
                    output.append(new_line)

    return output


def _get_url(league: Union[str, leagues.Sport]):
    url_params = URL_PARAMS[league]
    return BASE_URL.format("/".join(url_params))


class Bovada(SiteBaseClass):
    def __init__(self):
        super().__init__(SITE_NAME)

    def fetch_data(self, league: Union[str, leagues.Sport]) -> List[BettingData]:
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

