#
import csv
import os
import json
from datetime import datetime
from typing import List, Optional

from dataclasses import dataclass, astuple
import requests

import odds

CSV_FILENAME = "data.csv"
HISTORY_FILENAME = "history.json"
BASE_URL = "https://www.bovada.lv/services/sports/event/coupon/events/A/description/politics/us-politics?marketFilterId=rank&preMatchOnly=true&eventsLimit=50&lang=en"
HEADERS = {
    "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/75.0.3770.142 Safari/537.36",
}
_EVEN = "EVEN"

# If there are a lot of options for a line, take the top X rows and ignore the others.
_TOP_N_ROWS = 7


@dataclass
class BettingData:
    date: str = None
    group: str = None
    event: str = None
    line: str = None
    odds: int = None
    last_modified: str = None
    group_id: str = None
    event_id: str = None
    line_id: str = None

    def __post_init__(self):
        if self.odds == _EVEN:
            self.odds = 100
        self.odds = int(self.odds)
        self.date = datetime.now().strftime("%Y-%m-%d")

    @classmethod
    def from_dict(cls, input_dict: dict) -> "BettingData":
        temp = {
            k: input_dict[k] for k in input_dict if k in cls.__match_args__
        }
        return cls(**temp)

    def prettify(self):
        return (
            f"{self.odds:5.0f} ({odds.american_to_perc(self.odds)*100:.1f}%)\t"
            f"{self.line}"
        )


class ScrapeHistory:
    """Class for managing scrape history, so we avoid duplicate data."""
    _DATES_SCRAPED = "dates_scraped"

    def __init__(self):
        with open(os.path.join("data", HISTORY_FILENAME), "r") as f:
            self.history = json.load(f)

    def save(self):
        with open(os.path.join("data", HISTORY_FILENAME), "w") as f:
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


def pprint_data(data: List[BettingData]):
    """Pretty print the rows."""
    current_event = data[0].event
    print(f"\n{current_event}")

    for row in data:
        if row.event != current_event:
            current_event = row.event
            print(f"\n{current_event}")
        print(f"  {row.prettify()}")


def _save_raw_result(json_obj: dict):
    date_str = datetime.now().strftime("%Y_%m_%d")
    filename = f"data/raw/{date_str}.json"
    with open(filename, "w") as f:
        json.dump(json_obj, f, sort_keys=True, indent=2)


def _save_data(data: List[BettingData]):
    with open(os.path.join("data", CSV_FILENAME), "a", newline="") as f:
        writer = csv.writer(f)
        writer.writerows([astuple(row) for row in data])


def _scrape_bovada() -> dict:
    resp = requests.get(BASE_URL, headers=HEADERS)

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
            for line in event["displayGroups"][0]["markets"][0]["outcomes"][:_TOP_N_ROWS]:
                new_line = {
                    "group": group["path"][0]["description"],
                    "event": event["displayGroups"][0]["markets"][0]["description"],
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



