#
import csv
import os
from datetime import datetime
from typing import List

from dataclasses import dataclass, astuple
import bs4
import requests

CSV_FILENAME = "data.csv"
BASE_URL = "https://www.busr.ag/sportsbook/"
HEADERS = {
    'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/75.0.3770.142 Safari/537.36'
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


def _get_titles(soup: bs4.BeautifulSoup) -> List[str]:
    titles = soup.find_all("p", class_="game-line__tnt-team__name m-0")
    return [t.get_text().strip() for t in titles]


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


def _set_titles(betting_data: List[BettingData], titles: List[str]) -> List[BettingData]:
    current_league_id = betting_data[0].league_id
    current_title = titles.pop(0)

    for row in betting_data:
        if row.league_id != current_league_id:
            current_title = titles.pop(0)
            current_league_id = row.league_id
        row.set_title(current_title)

    return betting_data


def _set_pagename(betting_data: List[BettingData], pagename: str) -> List[BettingData]:
    """Set the pagename for each row."""
    for row in betting_data:
        row.set_pagename(pagename)
    return betting_data


if __name__ == "__main__":
    page_name = "presidential-elections"
    page = _scrape_page(page_name)
    soup = bs4.BeautifulSoup(page, "html.parser")

    titles = _get_titles(soup)
    results = soup.find_all("button", class_="col-6 lines-odds")
    data = [BettingData.from_dict(res.attrs) for res in results]
    data = _set_titles(data, titles)
    data = _set_pagename(data, page_name)

    _save_data(data)



