#
import csv
import os
import json
from datetime import datetime
from typing import List, Optional

from dataclasses import astuple
import requests

from src import const
from src.betting_data import BettingData, pprint_data


class ScrapeHistory:
    """Class for managing scrape history, so we avoid duplicate data."""
    _DATES_SCRAPED = "dates_scraped"

    def __init__(self):
        with open(os.path.join("data", const.HISTORY_FILENAME), "r") as f:
            self.history = json.load(f)

    def save(self):
        with open(os.path.join("data", const.HISTORY_FILENAME), "w") as f:
            json.dump(self.history, f, sort_keys=True, indent=2)

    def add(self):
        """Add date to the history and save."""
        current_date_str = datetime.now().strftime("%Y-%m-%d")
        if current_date_str in self.history[self._DATES_SCRAPED]:
            raise ValueError(f"Cannot add current date to history. Already exists: {current_date_str}")
        self.history[self._DATES_SCRAPED].append(current_date_str)
        self.save()

    def already_scraped(self, date_str: Optional[str] = None) -> bool:
        """Check if a date_str has been scraped already."""
        if not date_str:
            date_str = datetime.now().strftime("%Y-%m-%d")
        return date_str in self.history[self._DATES_SCRAPED]


def _save_raw_result(json_obj: dict):
    date_str = datetime.now().strftime("%Y_%m_%d")
    filename = f"data/raw/{date_str}.json"
    with open(filename, "w") as f:
        json.dump(json_obj, f, sort_keys=True, indent=2)


def _save_data(data: List[BettingData]):
    with open(os.path.join("data", const.CSV_FILENAME), "a", newline="") as f:
        writer = csv.writer(f)
        writer.writerows([astuple(row) for row in data])


def _scrape_bovada() -> dict:
    resp = requests.get(const.BASE_URL, headers=const.HEADERS)

    if not resp.ok:
        # TODO handle errors
        pass

    json_data = resp.json()
    _save_raw_result(json_data)

    return json_data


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


def scrape_bovada() -> List[BettingData]:
    """Scrape page and save data."""
    json_data = _scrape_bovada()
    results = _parse_json_data(json_data)
    data = [BettingData.from_dict(res) for res in results]
    return data


if __name__ == "__main__":
    history = ScrapeHistory()
    if not history.already_scraped():
        betting_data = scrape_bovada()
        pprint_data(betting_data)
        _save_data(betting_data)
        history.add()

        print(f"\nSuccess! Scraped {len(betting_data)} new rows.")
    else:
        print(f"\nFailure. Already scraped data today.")



