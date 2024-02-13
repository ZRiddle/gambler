"""Scrape data from Bovada's website."""
import dataclasses as dc
import datetime as dt
import functools
import re
import time
from typing import List, Optional

import bs4
import grequests
import requests
from sqlalchemy.orm import Session
from tqdm import tqdm

from src import leagues, utils, odds
from src.everygame import logger
from src.everygame import core as eg
from src.db import get_session, Book, Sport, Event, Line, Team, PodAlert, Bet
from src.proxy import get_smart_proxy_dict

_USE_PROXY = False

_SPORTS_TO_SCRAPE = [
    # POD sports
    leagues.Sport.SOCCER,
    leagues.Sport.TENNIS,
    leagues.Sport.BASKETBALL,
    leagues.Sport.HOCKEY,
    leagues.Sport.VOLLEYBALL,
    leagues.Sport.HANDBALL,
    leagues.Sport.FOOTBALL,
    leagues.Sport.MMA,
]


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
        sport = eg.SPORT_LOOKUP.get(sport_name, leagues.Sport.OTHER)
        return cls(sport=sport, league=league, href=href)


def _async_fetch_urls(url_list: List[str]) -> List[requests.Response]:
    MAX_CONNECTIONS = 7
    results = []
    while url_list:
        time.sleep(0.3)
        sublist = url_list[:MAX_CONNECTIONS]
        del url_list[:MAX_CONNECTIONS]
        if _USE_PROXY:
            rs = (grequests.get(u, headers=eg.HEADERS, proxies=get_smart_proxy_dict(), timeout=8) for u in sublist)
        else:
            rs = (grequests.get(u, headers=eg.HEADERS, timeout=8) for u in sublist)
        results.extend(grequests.map(rs))
    return results


@functools.lru_cache
def _fetch_leagues_from_menu() -> List[_League]:
    """Cached league list from menu."""
    resp = requests.get(eg.BASE_URL, headers=eg.HEADERS, proxies=get_smart_proxy_dict())
    soup = bs4.BeautifulSoup(resp.text, "html.parser")
    league_list = soup.find_all(class_="cl-c")
    all_leagues = [_League.from_tag(lg) for lg in league_list]

    # Filter bad leagues to limit calls
    all_leagues = [lg for lg in all_leagues if not eg.is_bad_league(lg.league)]
    return all_leagues


def fetch_leagues(sport: leagues.Sport) -> List[_League]:
    all_leagues = _fetch_leagues_from_menu()
    return [lg for lg in all_leagues if lg.sport == sport and not eg.is_bad_league(lg.league)]


def _clean_event_name(event: str, sport: leagues.Sport) -> str:
    sep = " v "
    if " vs " in event:
        sep = " vs "
    team1, team2 = [x.strip() for x in event.split(sep)]
    team1 = utils.clean_name(team1, sport)
    team2 = utils.clean_name(team2, sport)
    return f"{team1} vs {team2}"


def scrape_lines(commit: bool = True):
    """Scrape lines from BetUS's website."""
    with get_session() as session:
        for sport in _SPORTS_TO_SCRAPE:
            scrape_sport(session, sport)
        if commit:
            session.commit()
            logger.info("Committed all lines to the database")
    return


def scrape_sport(session: Session, sport: leagues.Sport):
    """Scrape lines for a specific sport."""
    if sport == leagues.Sport.BOXING:
        # Boxing and MMA are the same for everygame
        sport = leagues.Sport.MMA
    # Fetch all leagues for sport and scrape those pages.
    league_list = fetch_leagues(sport)
    url_list = [eg.BASE_URL + row.href for row in league_list]
    logger.info(f"Scraping {sport.capitalize()} events...")
    resp_list = _async_fetch_urls(url_list)
    success_count = sum([(resp is not None and resp.ok) for resp in resp_list])
    logger.debug(f"  Success: {success_count}/{len(resp_list)}")
    loop = [(lg, resp) for lg, resp in zip(league_list, resp_list)]
    for lg, resp in loop:
        fetch_league_data(session, lg.league, resp, sport)
    return


def fetch_league_data(
    session: Session,
    league: str,
    resp: requests.Response,
    sport: leagues.Sport,
):
    if resp is None or not resp.ok:
        reason = resp.reason if resp else resp
        logger.error(f"Response not okay for league: {league}, {reason}")
        return
    soup = bs4.BeautifulSoup(resp.text, "html.parser")
    return _parse_data(session, sport, league, soup)


def _parse_data(
    session: Session,
    sport: leagues.Sport,
    league: str,
    soup: bs4.BeautifulSoup,
):
    num_events = 0
    sport_id = Sport.get_or_create(session, name=sport.capitalize(), commit=True, verbose=True).id
    section_names = [x.text.strip() for x in soup.find_all(class_="title-string")]
    sections = soup.find_all(class_="markettable")
    for section, section_name in zip(sections, section_names):
        for game in section.find_all(class_="onemarket"):
            num_events += 1
            start_time_str = section.find(class_="eventdatetime")["title"].replace("<br/>", " ")
            gate_datetime = dt.datetime.strptime(start_time_str, '%m/%d/%Y %I:%M %p') - dt.timedelta(hours=7)
            href = game.find(class_="seeall")["href"]
            event_name = game.find(class_="cl-ttl").text.strip().replace("\n", " vs ").replace(" v ", " vs ")
            event_name = _clean_event_name(event_name, sport)
            team1_name, team2_name = event_name.split(" vs ")
            team1 = Team.get_or_create(session, commit=True, verbose=True, name=team1_name, sport_id=sport_id)
            team2 = Team.get_or_create(session, commit=True, verbose=True, name=team2_name, sport_id=sport_id)
            new_event = Event.get_or_create(
                session,
                verbose=True,
                commit=True,
                start_date=gate_datetime,
                sport_id=sport_id,
                team1_id=team1.id,
                team2_id=team2.id,
            )
            if not new_event.name:
                new_event.name = event_name
            if not new_event.league:
                new_event.league = league
            new_event.everygame_link = eg.BASE_URL + href
            session.commit()

    logger.debug(f"{sport.capitalize()} ({league}): Parsed {num_events} events")
    return


if __name__ == "__main__":
    scrape_lines()
    logger.info("Scrape complete")
