from datetime import datetime
from typing import List, Union

import requests

from src.proxy import get_smart_proxy_dict
from src import const
from src.betting_data import BettingData
from src import leagues
from src.websites import utils
from src.websites.core import SiteBaseClass

SITE_NAME = "Bovada"
DATE_FMT = "%Y-%m-%dT%H:%M:%S"  # TODO - move to const

WEBSITE_URL = "https://www.bovada.lv/sports{}"
BASE_URL = "https://www.bovada.lv/services/sports/event/coupon/events/A/description/{}?marketFilterId=def&preMatchOnly=true&eventsLimit=5000&lang=en"

URL_PARAMS = {
    leagues.COLLEGE_BASKETBALL: ["basketball", "college-basketball"],
    leagues.POLITICS: ["politics", "us-politics"],
    leagues.NHL: ["hockey"],
    leagues.MMA: ["ufc-mma"],
    leagues.LEAGUE_OF_LEGENDS: ["esports", "league-of-legends"],
    leagues.AUSTRALIAN_OPEN: ["tennis", "australian-open"],
    # Sports
    leagues.Sport.BASEBALL: ["baseball"],
    leagues.Sport.BASKETBALL: ["basketball"],
    leagues.Sport.BOXING: ["boxing"],
    leagues.Sport.ESPORTS: ["esports"],
    leagues.Sport.FOOTBALL: ["football"],
    leagues.Sport.HOCKEY: ["hockey"],
    leagues.Sport.MMA: ["ufc-mma"],
    leagues.Sport.RUGBY_UNION: ["rugby-union"],
    leagues.Sport.SOCCER: ["soccer"],
    leagues.Sport.TENNIS: ["tennis"],
    leagues.Sport.TABLE_TENNIS: ["table-tennis"],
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


def _get_last_name_only(name: str) -> str:
    """Get last name only for sports like tennis and MMA."""
    if " " not in name.strip():
        return name
    names = [x.strip() for x in name.strip().split(" ")]
    if len(names[-1]) > 1:
        return names[-1]
    return names[-2]


def _clean_doubles_name(name: str) -> str:
    """Clean doubles name to last names only

    input:  "Gonzalez M / Molteni A"
    output: "Gonzalez & Molteni"
    """
    if "/" in name:
        p1, p2 = name.strip().split("/")
        p1 = p1.strip().split(" ")[0]
        p2 = p2.strip().split(" ")[0]
        return f"{p1} & {p2}"

    return name


def _clean_doubles_event_name(event: str) -> str:
    """Clean doubles names to only last names.

    input:  "Gonzalez M / Molteni A vs Bopanna R / Ebden M"
    output: "Gonzalez & Molteni vs Bopanna & Ebden"
    """
    home, away = event.split(" vs ")
    home = _clean_doubles_name(home)
    away = _clean_doubles_name(away)

    return f"{home} vs {away}"


def _clean_event_name(event: str, sport: leagues.Sport) -> str:
    if "/" in event and " vs " in event:
        event = _clean_doubles_event_name(event)
    elif sport in [
        leagues.Sport.MMA, leagues.Sport.TENNIS, leagues.Sport.TABLE_TENNIS, leagues.Sport.BOXING
    ]:
        home, away = event.split(" vs ")
        return f"{_get_last_name_only(home)} vs {_get_last_name_only(away)}"
    return event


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

    for group in json_data:
        if league == leagues.Sport.ESPORTS:
            # Override the league
            league_fixed = [row["description"] for row in group["path"] if row["type"] == "COMPETITION"][0]
            league_fixed = _clean_league(league_fixed)
        elif league == leagues.Sport.BOXING:
            league_fixed = league.capitalize()
        else:
            try:
                league_fixed = [
                    row["description"] for row in group["path"][::-1] if row["type"] in ["TOURNAMENT", "LEAGUE"]
                ][0]
            except:
                league_fixed = league.capitalize()
        for event in group["events"]:
            for market in event["displayGroups"][0]["markets"]:
                if market["status"] == "S":
                    # This means betting it is suspended
                    continue
                for line in market["outcomes"][:const.TOP_N_ROWS]:
                    event_name = event["description"].strip()
                    line_name = line["description"].strip()
                    if league in leagues.ESPORTS_LEAGUES:
                        event_name = utils.clean_esports_name(event_name)
                        line_name = utils.clean_esports_name(line_name)
                    elif league in [
                        leagues.Sport.TENNIS, leagues.Sport.MMA, leagues.Sport.TABLE_TENNIS, leagues.Sport.BOXING,
                    ]:
                        line_name = _get_last_name_only(line_name)
                    handicap2 = line["price"].get("handicap2", "")
                    if handicap2:
                        handicap = line["price"].get("handicap", "") + ", " + handicap2
                    else:
                        handicap = line["price"].get("handicap", "")

                    new_line = {
                        "sport": league,
                        "league": league_fixed,
                        "event": _clean_event_name(event_name, league),
                        "market": _normalize_market_desc(market["description"]),
                        "line": _clean_doubles_name(line_name),
                        "value": handicap,
                        "odds": line["price"]["american"],
                        "last_modified": datetime.fromtimestamp(event["lastModified"] / 1000).strftime(DATE_FMT),
                        "start_time": datetime.fromtimestamp(event["startTime"] / 1000).strftime(DATE_FMT),

                        "group_id": group["path"][0]["id"],
                        "event_id": event["id"],
                        "line_id": line["id"],
                        "link": WEBSITE_URL.format(event.get("link")),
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
        resp = requests.get(url, headers=HEADERS, proxies=get_smart_proxy_dict(), verify=False)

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
# Bet 142.72 on Wichita State @ -150 odds

URL = "https://services.bovada.lv/services/sports/bet/betslip"
PAYLOAD = {
  "selection": [
    {
      "outcomeId": "1528514128",  # outcomes["id"]
      "id": 0,
      "system": "A",
      "priceId": "15609764551",  # outcomes["price]["id"]
      "oddsFormat": "AMERICAN"
    }
  ],
  "groups": {
    "group": [
      {
        "id": 0,
        "type": "STRAIGHT",
        "groupSelections": [
          {
            "groupSelection": [
              {
                "selectionId": 0,
                "order": 0,
                "isBanker": false
              }
            ]
          }
        ]
      }
    ]
  },
  "bets": {
    "bet": [
      {
        "betGroups": {
          "groupId": [
            0
          ]
        },
        "betType": "SINGLE",
        "isBox": false,
        "oddsFormat": "AMERICAN",
        "specifyingRisk": true,
        "stakePerLine": 14272  # amount of money
      }
    ]
  }
}

headers={
    "Authorization": "Bearer",
    "Dnt": "1",
    "Traceid": "",
    "X-Channel": "desktop",
    "X-Session-Id": "Bearer XXXX",
},
cookies={
"""

