#
import csv
import os
import json
from datetime import datetime
from typing import List, Optional

from dataclasses import dataclass, astuple
import bs4
import requests

import odds

CSV_FILENAME = "data.csv"
HISTORY_FILENAME = "history.json"
#BASE_URL = "https://www.busr.ag/sportsbook/"
BASE_URL = "https://api-offering.betonline.ag/api/offering/sports/get-contests-by-contest-type2"
HEADERS = {
    'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                  '(KHTML, like Gecko) Chrome/75.0.3770.142 Safari/537.36',
    'accept-language': 'en-US,en;q=0.9',
    'cache-control': 'max-age=0',
    'authority': 'api-offering.betonline.ag',
    'accept': 'application/json, text/plain, */*',
    'origin': 'https://www.betonline.ag',
    'content-type': 'application/json',
    'Sec-Ch-Ua': '"Not_A Brand";v="8", "Chromium";v="120", "Google Chrome";v="120"',
    'Sec-Ch-Ua-Mobile': '?0',
    'Sec-Ch-Ua-Platform': "macOS",
    'Sec-Fetch-Dest': 'empty',
    'Sec-Fetch-Mode': 'cors',
    'Sec-Fetch-Site': 'same-site',
}

PAYLOAD = {
    "ContestType": "us-election",
    "ContestType2": "president",
}


@dataclass
class BettingData:
    date: str = None
    id: str = None
    title: str = None
    pagename: str = None
    description: str = None
    gameid: str = None
    wager_type: str = None
    team: str = None
    team_vs: str = None
    spread: str = None
    odds: int = None
    sport_id: str = None
    league_id: str = None
    section: str = None
    islive: str = None
    linetournamentid: str = None
    sportid: str = None
    gamedate: str = None
    marketid: str = None
    linemarketid: str = None
    outcomeid: str = None
    markettype: str = None
    points: str = None

    def __post_init__(self):
        self.odds = int(self.odds)
        self.date = datetime.now().strftime("%Y-%m-%d")

    def set_title(self, title: str):
        self.title = title

    def set_pagename(self, pagename: str):
        self.pagename = pagename

    @classmethod
    def from_dict(cls, input_dict: dict) -> "BettingData":
        temp = {
            k.replace("data-", "").replace("-", "_"): input_dict[k]
            for k in input_dict if k.replace("data-", "").replace("-", "_") in cls.__match_args__
        }
        return cls(**temp)

    def prettify(self):
        return (
            f"{self.odds:5.0f} ({odds.american_to_perc(self.odds)*100:.2f}%)\t"
            f"{self.description}"
        )


class ScrapeHistory:
    """Class for managing scrape history, so we avoid duplicate data."""
    def __init__(self):
        with open(os.path.join("data", HISTORY_FILENAME), "r") as f:
            self.history = json.load(f)

    def save(self):
        with open(os.path.join("data", HISTORY_FILENAME), "w") as f:
            json.dump(self.history, f, sort_keys=True, indent=4)

    def add(self, pagename: str):
        """Add a pagename to the history for today's date."""
        if pagename not in self.history:
            self.history[pagename] = []
        current_date_str = datetime.now().strftime("%Y-%m-%d")
        if current_date_str in self.history[pagename]:
            raise ValueError(f"Cannot add current date to history for pagename={pagename}")
        self.history[pagename].append(current_date_str)

    def already_scraped(self, pagename: str, date_str: Optional[str] = None) -> bool:
        """Check if a pagename and date_str have been scraped already."""
        if not date_str:
            date_str = datetime.now().strftime("%Y-%m-%d")
        return pagename in self.history and date_str in self.history[pagename]


def pprint_page(data: List[BettingData]):
    """Pretty print the rows."""
    current_title = data[0].title
    print(f"\n{current_title}")

    for row in data:
        if row.title != current_title:
            current_title = row.title
            print(f"\n{current_title}")
        print(f"  {row.prettify()}")


def _get_titles(soup: bs4.BeautifulSoup) -> List[str]:
    titles = soup.find_all("p", class_="game-line__tnt-team__name m-0")
    return [t.get_text().strip() for t in titles]


def _set_titles(betting_data: List[BettingData], titles: List[str]) -> List[BettingData]:
    current_league_id = betting_data[0].league_id
    current_title = titles.pop(0)

    for row in betting_data:
        if row.league_id != current_league_id:
            current_title = titles.pop(0)
            current_league_id = row.league_id
        row.set_title(current_title)

    return betting_data


def _save_page(page_text: str, page_name: str):
    date_str = datetime.now().strftime("%Y_%m_%d")
    filename = f"data/raw/{page_name.replace('-', '_')}_{date_str}.txt"
    with open(filename, "w") as f:
        f.write(page_text)


def _save_data(data: List[BettingData]):
    with open(os.path.join("data", CSV_FILENAME), "a", newline="") as f:
        writer = csv.writer(f)
        writer.writerows([astuple(row) for row in data])


def _scrape_page(page_name: str) -> str:
    page = requests.get(BASE_URL + page_name, headers=HEADERS)

    if not page.ok:
        # TODO handle errors
        pass
    _save_page(page.text, page_name)

    return page.text


def _set_pagename(betting_data: List[BettingData], pagename: str) -> List[BettingData]:
    """Set the pagename for each row."""
    for row in betting_data:
        row.set_pagename(pagename)
    return betting_data


def scrape_page(pagename: str) -> List[BettingData]:
    """Scrape page and save data."""
    page = _scrape_page(pagename)
    soup = bs4.BeautifulSoup(page, "html.parser")

    titles = _get_titles(soup)
    results = soup.find_all("button", class_="col-6 lines-odds")
    data = [BettingData.from_dict(res.attrs) for res in results]
    data = _set_titles(data, titles)
    data = _set_pagename(data, pagename)

    return data


if __name__ == "__main__":
    pagename = "presidential-elections"
    history = ScrapeHistory()
    if not history.already_scraped(pagename):
        data = scrape_page(pagename)
        pprint_page(data)
        _save_data(data)
        history.add(pagename)



