from datetime import datetime
from typing import List

import requests

from src import const
from src.betting_data import BettingData
from src.websites import markets
from src.websites.core import SiteBaseClass

SITE_NAME = "bovada"

BASE_URL = "https://www.bovada.lv/services/sports/event/coupon/events/A/description/{}/{}?marketFilterId=def&preMatchOnly=true&eventsLimit=5000&lang=en"

URL_PARAMS = {
    markets.COLLEGE_BASKETBALL: ["basketball", "college-basketball"],
    markets.POLITICS: ["politics", "us-politics"],
}


HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/75.0.3770.142 Safari/537.36",
    "Dnt": "1",
    "Gsetting": "bolnasite",
}


def _parse_json_data(json_data: dict) -> List[dict]:
    output = []

    for group in json_data:
        for event in group["events"]:
            for market in event["displayGroups"][0]["markets"]:
                for line in market["outcomes"][:const.TOP_N_ROWS]:
                    new_line = {
                        "group": group["path"][0]["description"],
                        "event": event["description"],
                        "market": market["description"],
                        "line": line["description"],
                        "odds": line["price"]["american"],
                        "last_modified": datetime.fromtimestamp(event["lastModified"] / 1000).strftime("%Y-%m-%d %H:%M:%S"),

                        "group_id": group["path"][0]["id"],
                        "event_id": event["id"],
                        "line_id": line["id"],
                    }
                    output.append(new_line)

    return output


def _get_url(market: str):
    url_params = URL_PARAMS[market]
    return BASE_URL.format(*url_params)


class Bovada(SiteBaseClass):
    def __init__(self):
        super().__init__(SITE_NAME)

    def fetch_data(self, market: str) -> List[BettingData]:
        url = _get_url(market)
        resp = requests.get(url, headers=HEADERS)

        if not resp.ok:
            # TODO handle errors
            print(f"Response Not okay: {resp.reason}")
            pass

        json_data = resp.json()
        parsed_data = _parse_json_data(json_data)
        data = [BettingData.from_dict(res) for res in parsed_data]
        self.data = data
        return data
