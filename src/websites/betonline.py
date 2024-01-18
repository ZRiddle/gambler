import time
from typing import List
import requests

from src.betting_data import BettingData
from src import leagues
from src.websites.core import SiteBaseClass

SITE_NAME = "betonline"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/75.0.3770.142 Safari/537.36",
    "Dnt": "1",
    "Gsetting": "bolnasite",
}

CONTEST_URL = "https://api-offering.betonline.ag/api/offering/Sports/get-contests-by-contest-type"
LEAGUE_URL = "https://api-offering.betonline.ag/api/offering/Sports/offering-by-league"
SCHEDULE_TEXT_URL = "https://api-offering.betonline.ag/api/offering/Sports/offering-by-scheduletext"


BASE_PAYLOAD = {
    "ScheduleText": None,
    "filterTime": 0,
}

_MMA_MARKETS = ["octagon-54", "ufc-297", "ufc-298", "uae-warriors-46", "unified-mma-55"]

PAYLOAD_BY_MARKET = {
    leagues.COLLEGE_BASKETBALL: {
        "Sport": "basketball",
        "League": "ncaa",
    },
    leagues.POLITICS: {
        "ContestType": "us-election",
        "ContestType2": "trump-indictment",
    },
    leagues.NHL: {
        "Sport": "hockey",
        "League": "nhl",
    },
    "octagon-54": {
        "League": "mma",
        "ScheduleText": "octagon-54",
        "Sport": "martial-arts",
    },
    "ufc-297": {
        "League": "mma",
        "ScheduleText": "ufc-297",
        "Sport": "martial-arts",
    },
    "ufc-298": {
        "League": "mma",
        "ScheduleText": "ufc-298",
        "Sport": "martial-arts",
    },
    "uae-warriors-46": {
        "League": "mma",
        "ScheduleText": "uae-warriors-46",
        "Sport": "martial-arts",
    },
    "unified-mma-55": {
        "League": "mma",
        "ScheduleText": "unified-mma-55",
        "Sport": "martial-arts",
    },
}


def _get_payload(league: str) -> dict:
    output = {}
    output.update(BASE_PAYLOAD)
    output.update(PAYLOAD_BY_MARKET[league])
    return output


def _parse_market_line_odds(game_data: dict) -> List[tuple]:
    output = [
        (
            "Point Spread",
            game_data["AwayTeam"],
            game_data["AwayLine"]["SpreadLine"]["Point"],
            game_data["AwayLine"]["SpreadLine"]["Line"],
        ),
        (
            "Point Spread",
            game_data["HomeTeam"],
            game_data["HomeLine"]["SpreadLine"]["Point"],
            game_data["HomeLine"]["SpreadLine"]["Line"],
        ),
        ("MoneyLine", game_data["AwayTeam"], None, game_data["AwayLine"]["MoneyLine"]["Line"]),
        ("MoneyLine", game_data["HomeTeam"], None, game_data["HomeLine"]["MoneyLine"]["Line"]),
        (
            "Total",
            "Over",
            game_data["TotalLine"]["TotalLine"]["Point"],
            game_data["TotalLine"]["TotalLine"]["Over"]["Line"]),
        (
            "Total",
            "Under",
            game_data["TotalLine"]["TotalLine"]["Point"],
            game_data["TotalLine"]["TotalLine"]["Under"]["Line"],
        ),
    ]
    return output


def _get_event(game, league: str):
    if league in _MMA_MARKETS:
        return f"{game['HomeTeam']} vs {game['AwayTeam']}"
    return f"{game['AwayTeam']} @ {game['HomeTeam']}"


def _parse_json_data(json_data: dict, league: str) -> List[dict]:

    output = []

    for game in json_data["GameOffering"]["GamesDescription"]:
        parsed_data = _parse_market_line_odds(game["Game"])
        for row in parsed_data:
            if row[3] in ["0", 0, None]:
                # This means it isn't a valid bet
                continue
            new_line = {
                "league": league,
                "event": _get_event(game["Game"], league),
                "market": row[0],
                "line": row[1],
                "value": row[2],
                "odds": row[3],
                "last_modified": None,
                "start_time": game["Game"]["WagerCutOff"],

                "group_id": 0,
                "event_id": 0,
                "line_id": 0,
            }
            output.append(new_line)
    return output


class BetOnline(SiteBaseClass):
    def __init__(self):
        super().__init__(SITE_NAME)

    def fetch_data(self, league: str) -> List[BettingData]:
        if league == leagues.MMA:
            data = []
            for l in _MMA_MARKETS:
                data.extend(self._fetch_data(l, SCHEDULE_TEXT_URL))
            self.data = data
            return data
        return self._fetch_data(league, LEAGUE_URL)

    def _fetch_data(self, league: str, url: str) -> List[BettingData]:
        time.sleep(0.5)
        payload = _get_payload(league)
        resp = requests.post(url, json=payload, headers=HEADERS)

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
# Betting data
URL = "https://api-betslip.betonline.ag/betslip/place-bets"
PAYLOAD = {"state":{"lines":[{"eventId":490295683,"marketId":1,"selectionId":686,"periodId":0,"wagerType":2,"overUnder":0,"marketType":0,"source":3}],"straight":{"picks":[{"lineIndex":0,"odds":-165,"points":0,"initialOdds":-165,"initialPoints":0,"toRisk":2.01,"pitcherOption":-1,"useFreePlay":false}]},"parlay":{"picks":[],"toRisk":0},"robin":{"picks":[],"robinOptions":[]},"teaser":{"picks":[]},"ifbet":{"picks":[],"ifBetOptionSelected":0},"reverse":{"picks":[]}},"isConfirmedBet":true,"lineChangeOption":1,"device":3},
HEADERS = {
    "authorization": "Bearer ",
    "dnt": "1",
    "gsetting": "bolnasite",
})
"""


