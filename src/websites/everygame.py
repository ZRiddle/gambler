import dataclasses as dc
import datetime as dt
from functools import lru_cache
import re
import time
from typing import List, Union, Optional, Dict

import bs4
import grequests
from bs4 import BeautifulSoup
import requests
import tqdm

from src.const import TQDM_BAR_FORMAT
from src import leagues
from src import odds
from src.betting_data import BettingData
from src.websites.core import SiteBaseClass
from src.websites import utils

SITE_NAME = "EveryGame"

BASE_URL = "https://sports.everygame.eu"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/75.0.3770.142 Safari/537.36",
    "Dnt": "1",
}

_SPORT_LOOKUP = {
    "American-Football": leagues.Sport.FOOTBALL,
    "Baseball":  leagues.Sport.BASEBALL,
    "Basketball": leagues.Sport.BASKETBALL,
    "Boxing-UFC": leagues.Sport.MMA,
    "Esports":  leagues.Sport.ESPORTS,
    "Ice-Hockey":  leagues.Sport.HOCKEY,
    "Soccer":  leagues.Sport.SOCCER,
    "Tennis":  leagues.Sport.TENNIS,
    "Volleyball":  leagues.Sport.VOLLEYBALL,
}

_BAD_LEAGUE_MATCHES = [
    "props", "divisions", "conferences", "specials", "outrights",
]


def _is_bad_league(league_name: str) -> bool:
    for match in _BAD_LEAGUE_MATCHES:
        if match.lower() in league_name.lower():
            return True
    return False


@dc.dataclass
class _League:
    sport: leagues.Sport
    league: str
    href: str

    @classmethod
    def from_tag(cls, tag: bs4.element.Tag) -> "_League":
        """Creates class from bs4 tag."""
        league = re.sub(r'\s+', ' ', tag.text.strip())
        href = tag["href"]
        sport_name = href.split("/")[3]
        sport = _SPORT_LOOKUP.get(sport_name, leagues.Sport.OTHER)

        return cls(sport=sport, league=league, href=href)


@lru_cache
def _fetch_leagues_from_menu() -> List[_League]:
    """Cached league list from menu."""
    resp = requests.get(BASE_URL, headers=HEADERS)
    soup = bs4.BeautifulSoup(resp.text, "html.parser")
    league_list = soup.find_all(class_="cl-c")
    all_leagues = [_League.from_tag(lg) for lg in league_list]

    # Filter bad leagues to limit calls
    all_leagues = [lg for lg in all_leagues if not _is_bad_league(lg.league)]
    return all_leagues


def fetch_leagues(sport: leagues.Sport) -> List[_League]:
    all_leagues = _fetch_leagues_from_menu()
    return [lg for lg in all_leagues if lg.sport == sport]


def _parse_data(soup: bs4.BeautifulSoup, league: str, sport: Optional[leagues.Sport] = None) -> List[dict]:
    output = []
    section_names = [soup.find_all(class_="title-string").text.strip()]
    sections = soup.find_all(class_="tbody")
    for section, section_name in zip(sections, section_names):
        # ~~Section Name Evaluation~~
        # "Game Lines" -> lines ["Spread", "Total", "Money Line"]

        # These map to a line for part of the game and have Spread and Total
        # "1st Half", "1st Quarter",

        # These map to 1 market
        # "Game Winner" (Hockey) -> MoneyLine - 3 columns- middle is for Tie
        # "Match Winner" (Tennis) -> MoneyLine, 2 columns
        # "Match Winner" (Soccer/Handball) -> MoneyLine, 3 columns
        # "To Win Fight" (MMA) -> MoneyLine, 2 columns
        # "Spread" -> Point Spread
        # "Game Total" -> Total
        # "Match Goals 1.5" -> Total
        # "Match Goals 2.5" -> Total
        # "Match Goals 3.5" -> Total
        # Others: ["Team Total", "Total Rounds"]
        start_time_str = section.find(class_="eventdatetime")["title"].replace("<br/>", " ")
        start_time = dt.datetime.strptime(start_time_str, '%m/%d/%Y %I:%M %p').strftime('%Y-%m-%dT%H:%M:%S')

        for game in section.find_all(class_="onemarket"):
            href = game.find(class_="seeall")["href"]
            away_team = game.find(class_="ustop").text.strip()
            home_team = game.find(class_="usbot").text.strip()


    return output


def _async_fetch_urls(url_list: List[str]) -> List[requests.Response]:
    MAX_CONNECTIONS = 6
    results = []
    while url_list:
        time.sleep(0.3)
        sublist = url_list[:MAX_CONNECTIONS]
        del url_list[:MAX_CONNECTIONS]
        rs = (grequests.get(u, headers=HEADERS, timeout=1) for u in sublist)
        results.extend(grequests.map(rs))
    return results


class EveryGame(SiteBaseClass):
    def __init__(self):
        super().__init__(SITE_NAME)

    def fetch_data(self, sport: leagues.Sport) -> List[BettingData]:
        output = []
        # Fetch all leagues for sport and scrape those pages.
        league_list = fetch_leagues(sport)
        url_list = [BASE_URL + row.href for row in league_list]
        resp_list = _async_fetch_urls(url_list)
        success_count = sum([(resp is not None and resp.ok) for resp in resp_list])
        print(f"[EveryGame] Success: {success_count}/{len(resp_list)}")
        loop = [(lg, resp) for lg, resp in zip(league_list, resp_list)]
        for lg, resp in tqdm.tqdm(
            loop, desc=f"[EveryGame] searching {len(league_list):2.0f} leagues", bar_format=TQDM_BAR_FORMAT,
        ):
            output.extend(self.fetch_league_data(lg.league, resp, sport))

        self.data = output
        return output

    def fetch_league_data(
        self,
        league: str,
        resp: requests.Response,
        sport: Optional[leagues.Sport] = None,
    ) -> List[BettingData]:
        if resp is None or not resp.ok:
            reason = resp.reason if resp else resp
            print(f"[BetUS] Response not okay for league: {league}, {reason}")
            return []
        soup = BeautifulSoup(resp.text, "html.parser")
        parsed_data = _parse_data(soup, league, sport)
        data = [BettingData.from_dict(res) for res in parsed_data]
        self.data = data
        return data
