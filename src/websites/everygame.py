"""
# ~~Section Name Evaluation~~
# "Game Lines" -> lines ["Spread", "Total", "Money Line"]

# These map to a line for part of the game and have Spread and Total
# "1st Half", "1st Quarter",

# These map to 1 market
# "Game Winner" (Hockey) -> MoneyLine - 3 columns - middle is for tie
# "Match Winner" (Tennis) -> MoneyLine, 2 columns
# "Match Winner" (Soccer/Handball) -> MoneyLine, 3 columns
# "To Win Fight" (MMA) -> MoneyLine, 2 columns
# "Spread" -> Point Spread
# "Game Total" -> Total
# "Match Goals 1.5" -> Total
# "Match Goals 2.5" -> Total
# "Match Goals 3.5" -> Total
# Others: ["Team Total", "Total Rounds"]

"""
import dataclasses as dc
import datetime as dt
from functools import lru_cache
import re
import time
from typing import List, Optional

import bs4
import grequests
from bs4 import BeautifulSoup
import requests
import tqdm

from src.proxy import get_smart_proxy_dict
from src.const import TQDM_BAR_FORMAT
from src import leagues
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
    "Rugby":  leagues.Sport.RUGBY_UNION,
    "Soccer":  leagues.Sport.SOCCER,
    "Tennis":  leagues.Sport.TENNIS,
    "Table-Tennis": leagues.Sport.TABLE_TENNIS,
    "Volleyball":  leagues.Sport.VOLLEYBALL,
}

_BAD_LEAGUE_MATCHES = [
    "props", "divisions", "conferences", "specials", "outrights", "salami"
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


_MONEY_LINE_SECTIONS = ["Game Winner", "Match Winner", "To Win Fight", "To Win Fight (2-Way)"]
_TOTAL_SECTIONS = ["Game Total", "Match Total Games"]
_SPREAD_SECTIONS = ["Spread", "Match Handicap Games"]


def _get_market_name(section: str, market: str) -> str:
    if section in _MONEY_LINE_SECTIONS or (section == "Game Lines" and market == "Money Line"):
        return "MoneyLine"
    if section in _TOTAL_SECTIONS:
        return "Total"
    if section in _SPREAD_SECTIONS:
        return "Point Spread"
    if section in ["Game Lines", ]:
        return market.replace(" ", "").replace("Spread", "Point Spread")
    return f"{section} - {market}"


@dc.dataclass
class _Line:
    sport: leagues.Sport
    event_name: str
    market_name: str
    line_name: str
    odds_text: str
    value: str
    start_time: str
    has_draw: bool
    href: str
    line_id: str

    @classmethod
    def from_bet(
        cls,
        bet: bs4.element.Tag,
        sport: leagues.Sport,
        event: str,
        section: str,
        market: str,
        start_time: str,
        has_draw: bool,
        href: str,
    ) -> "_Line":
        market_name = _get_market_name(section, market)
        # value is none for MoneyLines
        value = bet.find(class_="fleft")
        value = value if value is None else value.text.strip()

        line_id = bet.find(class_="bs")["data-o-id"]
        line_name = bet["title"].strip()
        odds_text = bet.find(class_="odds").text.strip()
        if "Total" in market_name:
            if value:
                if "\xa0" in value:
                    line_name, value = value.split("\xa0")
                else:
                    pass
        elif "Spread" in market_name:
            # Spread titles looks like this: "Portland Trail Blazers +3.5"
            # Reverse string, remove before first space, reverse again
            line_name = line_name[::-1].split(" ", 1)[-1][::-1]

        if sport in [leagues.Sport.MMA, leagues.Sport.TENNIS, leagues.Sport.TABLE_TENNIS]:
            line_name = _get_last_name_only(line_name)
        elif sport == leagues.Sport.ESPORTS:
            line_name = utils.clean_esports_name(line_name)

        return cls(
            sport=sport,
            event_name=event,
            market_name=market_name,
            line_name=line_name,
            odds_text=odds_text,
            value=value,
            start_time=start_time,
            has_draw=has_draw,
            href=BASE_URL+href,
            line_id=line_id,
        )

    def to_dict(self, league: str) -> dict:
        return {
            "sport": self.sport,
            "league": league,
            "event": self.event_name,
            "market": self.market_name,
            "line": self.line_name,
            "value": self.value,
            "odds": self.odds_text,
            "has_draw_line": self.has_draw,
            "last_modified": None,
            "start_time": self.start_time,

            "group_id": 0,
            "event_id": 0,
            "line_id": self.line_id,
            "link": self.href,
        }


@lru_cache
def _fetch_leagues_from_menu() -> List[_League]:
    """Cached league list from menu."""
    resp = requests.get(BASE_URL, headers=HEADERS, proxies=get_smart_proxy_dict())
    soup = bs4.BeautifulSoup(resp.text, "html.parser")
    league_list = soup.find_all(class_="cl-c")
    all_leagues = [_League.from_tag(lg) for lg in league_list]

    # Filter bad leagues to limit calls
    all_leagues = [lg for lg in all_leagues if not _is_bad_league(lg.league)]
    return all_leagues


def fetch_leagues(sport: leagues.Sport) -> List[_League]:
    all_leagues = _fetch_leagues_from_menu()
    return [lg for lg in all_leagues if lg.sport == sport and not _is_bad_league(lg.league)]


def _get_last_name_only(name: str) -> str:
    """Get last name only for sports like tennis and MMA."""
    if "/" in name:
        p1, p2 = name.split("/")
        p1 = p1.split(" ")[0]
        p2 = p2.split(" ")[0]
        return f"{p1} & {p2}"
    # Otherwise assume its first then last
    return name.strip().split(" ")[-1].strip()


def _get_last_names_only(event: str) -> str:
    """Fix MMA and Tennis names.

    Singles: Qinwen Zheng v Aryna Sabalenka
    Doubles: Kichenok L/Ostapenko J v Hsieh/Mertens
    """
    sep = " v "
    if " vs " in event:
        sep = " vs "
    team1, team2 = [x.strip() for x in event.split(sep)]
    team1 = _get_last_name_only(team1)
    team2 = _get_last_name_only(team2)
    return f"{team1} vs {team2}"


def _parse_data(soup: bs4.BeautifulSoup, league: str, sport: Optional[leagues.Sport] = None) -> List[dict]:
    all_bets = []
    section_names = [x.text.strip() for x in soup.find_all(class_="title-string")]
    sections = soup.find_all(class_="markettable")
    for section, section_name in zip(sections, section_names):
        start_time_str = section.find(class_="eventdatetime")["title"].replace("<br/>", " ")
        start_time = dt.datetime.strptime(start_time_str, '%m/%d/%Y %I:%M %p').strftime('%Y-%m-%dT%H:%M:%S')

        market_names = [x.text.strip() for x in section.find(class_="thead").find_all(class_="res2")]
        if not market_names:
            market_names = [x.text.strip() for x in section.find(class_="thead").find_all(class_="res3")]
        has_draw = "X" in market_names
        for game in section.find_all(class_="onemarket"):
            href = game.find(class_="seeall")["href"]
            event_name = game.find(class_="cl-ttl").text.strip().replace("\n", " vs ").replace(" v ", " vs ")
            if sport in [leagues.Sport.TENNIS, leagues.Sport.MMA, leagues.Sport.TABLE_TENNIS]:
                event_name = _get_last_names_only(event_name)
            if sport == leagues.Sport.ESPORTS:
                event_name = utils.clean_esports_name(event_name)

            columns = game.find_all(class_="res2")
            if not columns:
                columns = game.find_all(class_="res3")
            for column, market_name in zip(columns, market_names):
                bets = column.find_all(class_="tablebutton")
                all_bets.extend([
                    _Line.from_bet(
                        bet,
                        sport=sport,
                        event=event_name,
                        section=section_name,
                        market=market_name,
                        start_time=start_time,
                        has_draw=has_draw,
                        href=href
                    ) for bet in bets
                ])

    return [bet.to_dict(league) for bet in all_bets]


# TODO - pull this out to utils
def _async_fetch_urls(url_list: List[str]) -> List[requests.Response]:
    MAX_CONNECTIONS = 10
    results = []
    while url_list:
        time.sleep(0.3)
        sublist = url_list[:MAX_CONNECTIONS]
        del url_list[:MAX_CONNECTIONS]
        rs = (grequests.get(u, headers=HEADERS, timeout=5, proxies=get_smart_proxy_dict()) for u in sublist)
        results.extend(grequests.map(rs))
    return results


class EveryGame(SiteBaseClass):
    def __init__(self):
        super().__init__(SITE_NAME)

    def fetch_data(self, sport: leagues.Sport) -> List[BettingData]:
        if sport == leagues.Sport.BOXING:
            # Boxing and MMA are the same for everygame
            sport = leagues.Sport.MMA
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
            print(f"[EveryGame] Response not okay for league: {league}, {reason}")
            return []
        soup = BeautifulSoup(resp.text, "html.parser")
        parsed_data = _parse_data(soup, league, sport)

        data = [BettingData.from_dict(res) for res in parsed_data]
        self.data = data
        return data
