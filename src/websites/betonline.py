
from datetime import datetime
from typing import List
import requests

from src import const
from src.betting_data import BettingData
from src.websites import markets
from src.websites.core import SiteBaseClass

SITE_NAME = "betonline"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/75.0.3770.142 Safari/537.36",
    "Dnt": "1",
    "Gsetting": "bolnasite",
}

CONTEST_URL = "https://api-offering.betonline.ag/api/offering/Sports/get-contests-by-contest-type"
LEAGUE_URL = "https://api-offering.betonline.ag/api/offering/Sports/offering-by-league"

BASE_PAYLOAD = {
    "ScheduleText": None,
    "filterTime": 0,
}

PAYLOAD_BY_MARKET = {
    markets.COLLEGE_BASKETBALL: {
        "Sport": "basketball",
        "League": "ncaa",
    },
    markets.POLITICS: {
        "ContestType": "us-election",
        "ContestType2": "trump-indictment",
        "filterTime": 0,
    }
}

_MARKET_LINES = [
    "AwayLine", "HomeLine", "TotalLine",
]


def _get_payload(market: str) -> dict:
    output = {}
    output.update(BASE_PAYLOAD)
    output.update(PAYLOAD_BY_MARKET[market])
    return output

_MARKET_NAMES = ["Point Spread", "MoneyLine", "Total"]


def _parse_market_line_odds(game_data: dict) -> List[tuple]:
    output = [
        ("Point Spread", game_data["AwayTeam"], game_data["AwayLine"]["SpreadLine"]["Line"]),
        ("Point Spread", game_data["HomeTeam"], game_data["HomeLine"]["SpreadLine"]["Line"]),
        ("MoneyLine", game_data["AwayTeam"], game_data["AwayLine"]["MoneyLine"]["Line"]),
        ("MoneyLine", game_data["HomeTeam"], game_data["HomeLine"]["MoneyLine"]["Line"]),
        ("Total", "Over", game_data["TotalLine"]["TotalLine"]["Over"]["Line"]),
        ("Total", "Under", game_data["TotalLine"]["TotalLine"]["Under"]["Line"]),
    ]
    return output


def _parse_json_data(json_data: dict) -> List[dict]:
    output = []

    for game in json_data["GameOffering"]["GamesDescription"]:
        parsed_data = _parse_market_line_odds(game["Game"])
        for row in parsed_data:
            new_line = {
                "group": json_data["GameOffering"]["League"],
                "event": f"{game['Game']['AwayTeam']} @ {game['Game']['HomeTeam']}",
                "market": row[0],
                "line": row[1],
                "odds": row[2],
                "last_modified": None,

                "group_id": 0,
                "event_id": 0,
                "line_id": 0,
            }
            output.append(new_line)
    return output


class BetOnline(SiteBaseClass):
    def __init__(self):
        super().__init__(SITE_NAME)

    def fetch_data(self, market: str) -> List[BettingData]:
        payload = _get_payload(market)
        resp = requests.post(LEAGUE_URL, json=payload, headers=HEADERS)

        if not resp.ok:
            # TODO handle errors
            print(f"Response Not okay: {resp.reason}")
            pass
        json_data = resp.json()
        parsed_data = _parse_json_data(json_data)
        data = [BettingData.from_dict(res) for res in parsed_data]
        self.data = data
        return data



