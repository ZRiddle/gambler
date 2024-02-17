"""Scrape data from Bovada's website."""
import datetime as dt
import functools
import time
from typing import List, Optional

import bs4
import grequests
import requests
from sqlalchemy.orm import Session

from src import leagues, utils
from src.betus import logger
from src.betus import core as bu
from src.websites.betus import parse_lines
from src.db import get_session, Sport, Event, Team
from src.proxy import get_smart_proxy_dict

_USE_PROXY = False
_ASYNC_CALLS = False

_SPORTS_TO_SCRAPE = [
    # POD sports
    leagues.Sport.SOCCER,
    leagues.Sport.BASKETBALL,
    leagues.Sport.HOCKEY,
    leagues.Sport.VOLLEYBALL,
    leagues.Sport.HANDBALL,
    # leagues.Sport.FOOTBALL,
    leagues.Sport.TENNIS,
    leagues.Sport.MMA,
]


def _async_fetch_urls(url_list: List[str]) -> List[requests.Response]:
    MAX_CONNECTIONS = 1
    results = []
    while url_list:
        time.sleep(0.5)
        sublist = url_list[:MAX_CONNECTIONS]
        del url_list[:MAX_CONNECTIONS]
        if _USE_PROXY:
            rs = (grequests.get(u, headers=bu.HEADERS, proxies=get_smart_proxy_dict(), timeout=8) for u in sublist)
        else:
            rs = (grequests.get(u, headers=bu.HEADERS, timeout=8) for u in sublist)
        results.extend(grequests.map(rs))
    return results


@functools.lru_cache
def _fetch_menu_soup() -> bs4.BeautifulSoup:
    resp = requests.get(bu.URL.format("nhl"), headers=bu.HEADERS, proxies=get_smart_proxy_dict())

    if not resp.ok:
        logger.error(f"Response Not okay: {resp.reason}")
        raise Exception(f"Response Not okay: {resp.reason}")

    return bs4.BeautifulSoup(
        resp.text.replace('class="col-3 p-0', 'class="g-ln col-3 p-0'),
        "html.parser",
    )


def fetch_leagues(sport: leagues.Sport) -> List[dict]:
    """Fetch all the leagues for a given sport."""
    output = []
    sport_name = bu.SPORT_NAME_LOOKUP.get(sport, sport.capitalize()).replace(" ", "-")
    soup = _fetch_menu_soup()
    sport_list = soup.find(class_=sport_name)
    if sport_list is None:
        logger.error(f"Failed to find list for Sport={sport}, sport_name={sport_name}")
        return output
    league_list = sport_list.find_all('li')
    for lg in league_list:
        league_name = lg.a.text.strip()
        league_href = lg.a['href']
        if bu.is_bad_league(league_name):
            continue
        output.append({"name": league_name, "href": league_href})
    return output


def scrape_lines(commit: bool = True, sport: Optional[leagues.Sport] = None):
    """Scrape lines from BetUS's website."""
    sports_to_scrape = _SPORTS_TO_SCRAPE
    if sport:
        sports_to_scrape = [sport]
    with get_session() as session:
        for spr in sports_to_scrape:
            scrape_sport(session, spr)
        if commit:
            session.commit()
            logger.info("Committed all lines to the database")
    return


def scrape_sport(session: Session, sport: leagues.Sport):
    """Scrape lines for a specific sport."""
    # Fetch all leagues for sport and scrape those pages.
    logger.info(f"Fetching leagues for {sport.capitalize()}")
    league_list = fetch_leagues(sport)
    if _ASYNC_CALLS:
        url_list = [bu.BASE_URL.format(lg["href"]) for lg in league_list if not bu.is_bad_league(lg["name"])]
        resp_list = _async_fetch_urls(url_list)
        success_count = sum([(resp is not None and resp.ok) for resp in resp_list])
        logger.debug(f"  Success: {success_count}/{len(resp_list)}")
        loop = [(lg, resp) for lg, resp in zip(league_list, resp_list)]
        for lg, resp in loop:
            fetch_league_data(session, lg["name"], resp, sport)
        return
    for lg in league_list:
        time.sleep(0.4)
        if bu.is_bad_league(lg["name"]):
            continue
        resp = requests.get(bu.BASE_URL.format(lg["href"]), headers=bu.HEADERS)
        if resp.status_code == 429:
            logger.error("Too many requests")
            time.sleep(5)
            return
        fetch_league_data(session, lg["name"], resp, sport)


def fetch_league_data(
    session: Session,
    league: str,
    resp: requests.Response,
    sport: leagues.Sport,
):
    if resp is None or not resp.ok:
        reason = resp.reason if resp else resp
        logger.error(f"Response not okay for league: {league}, {reason}")
        return []
    soup = bs4.BeautifulSoup(
        resp.text.replace('class="col-3 p-0', 'class="g-ln col-3 p-0'),
        "html.parser",
    )
    return _parse_data(session, sport, league, soup)


def _get_event(game_data, sport: Optional[leagues.Sport] = None):
    team0 = utils.clean_name(game_data[0]['Team'], sport)
    team1 = utils.clean_name(game_data[1]['Team'], sport)
    return f"{team0} vs {team1}"


def _parse_data(
    session: Session,
    sport: leagues.Sport,
    league: str,
    soup: bs4.BeautifulSoup,
):
    output = []
    num_events = 0
    sport_id = Sport.get_or_create(session, name=sport.capitalize(), commit=True, verbose=True).id
    blocks = soup.find_all(id="game-block")
    if not blocks:
        blocks = soup.find_all(class_="game-block")
    for block in blocks:
        game_date = block.find(class_="date font-weight-normal").text
        try:
            game_date = game_date.split("\xa0")[0]
        except:
            logger.error(f"broke on game date: {game_date}")
            continue
        games = block.find_all(class_="normal")
        for game in games:
            num_events += 1
            game_time = game.find(class_="time").text.strip()
            gate_datetime = dt.datetime.strptime(
                dt.datetime.strptime(game_date, '%a, %b %d, %Y').strftime("%Y-%m-%d")
                + dt.datetime.strptime(game_time, "%I:%M%p").strftime("T%H:%M:%S"),
                "%Y-%m-%dT%H:%M:%S",
            ) - dt.timedelta(hours=2)  # Convert from EST
            game_link = game.find(class_="link-markets")["href"]
            bet_text = [r.text.strip() for r in game.find_all(class_="g-ln")]
            game_lines = parse_lines(bet_text)
            event_name = _get_event(game_lines, sport)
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
            new_event.betus_link = bu.BASE_URL.format(game_link)
            session.commit()

    logger.debug(f"{sport.capitalize()} ({league}): Parsed {num_events} events")
    return output


if __name__ == "__main__":
    scrape_lines()
    logger.info("Scrape complete")
