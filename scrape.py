#
from typing import List

from dataclasses import dataclass, field
import bs4
import requests

BASE_URL = "https://www.busr.ag/sportsbook/"
HEADERS = {
    'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/75.0.3770.142 Safari/537.36'
}


@dataclass
class BettingData:
    id: str = field(default_factory=list, metadata={'key': 'id'})
    class_name: list[str] = None
    data_description: str = None
    data_gameid: str = None
    data_wager_type: str = None
    data_team: str = None
    data_team_vs: str = field(default=None, metadata={'key': 'data-team-vs'})
    data_spread: str = field(default=None, metadata={'key': 'data-spread'})
    data_odds: int = field(default=0, metadata={'key': 'data-odds'})
    data_sport_id: str = field(default=None, metadata={'key': 'data-sport-id'})
    data_league_id: str = field(default=None, metadata={'key': 'data-league-id'})
    data_section: str = field(default=None, metadata={'key': 'data-section'})
    data_islive: str = field(default=None, metadata={'key': 'data-islive'})
    data_linetournamentid: str = field(default=None, metadata={'key': 'data-linetournamentid'})
    data_sportid: str = field(default=None, metadata={'key': 'data-sportid'})
    data_gamedate: str = field(default=None, metadata={'key': 'data-gamedate'})
    data_marketid: str = field(default=None, metadata={'key': 'data-marketid'})
    data_linemarketid: str = field(default=None, metadata={'key': 'data-linemarketid'})
    data_outcomeid: str = field(default=None, metadata={'key': 'data-outcomeid'})
    data_markettype: str = field(default=None, metadata={'key': 'data-markettype'})
    data_points: str = field(default=None, metadata={'key': 'data-points'})

    def __post_init__(self):
        self.data_odds = int(self.data_odds)

    @classmethod
    def from_dict(cls, input_dict: dict) -> "BettingData":
        temp = {k.replace("-", "_"): input_dict[k] for k in input_dict if k.replace("-", "_") in cls.__match_args__}
        print(temp)
        return cls(**temp)


def _get_titles(soup: bs4.BeautifulSoup) -> List[str]:
    titles = soup.find_all("p", class_="game-line__tnt-team__name m-0")
    return [t.get_text().strip() for t in titles]


def scrape_page(page_name: str) -> requests.Response:
    page = requests.get(BASE_URL + page_name, headers=HEADERS)

    if not page.ok:
        # TODO handle errors
        pass

    return page


page = scrape_page("presidential-elections")
soup = bs4.BeautifulSoup(page.content, "html.parser")

results = soup.find_all("button", class_="col-6 lines-odds")



