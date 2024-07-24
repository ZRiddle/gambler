"""Scrape data from Bovada's website."""
import asyncio
import dataclasses as dc
import datetime as dt
import functools
import cachetools.func
import re
import time
from typing import List, Optional

import bs4
import grequests
import requests
from sqlalchemy.orm import Session

from src import leagues, utils, global_config as conf, const
from src.bet.utils import red
from src.book.everygame import logger
from src.book.everygame import core as eg
from src.db import get_session, Book, Sport, Event, Line, Team, PodAlert, get_matching_lines
from src.pod import pod_scraper
from src.utils import MLB_ACCRONYM_MAP

_SPORTS_TO_SCRAPE = [
    # POD sports
    leagues.Sport.BASEBALL,
    leagues.Sport.TENNIS,
    leagues.Sport.BASKETBALL,
    leagues.Sport.HOCKEY,
    leagues.Sport.MMA,
    leagues.Sport.VOLLEYBALL,
    leagues.Sport.HANDBALL,
    leagues.Sport.SOCCER,
    leagues.Sport.FOOTBALL,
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


@functools.lru_cache
def _fetch_leagues_from_menu() -> List[_League]:
    """Cached league list from menu."""
    resp = requests.get(
        eg.BASE_URL,
        headers=eg.HEADERS,
        proxies=conf.EveryGame.PROXY.get_dict(conf.EveryGame.USE_PROXY),
    )
    soup = bs4.BeautifulSoup(resp.text, "html.parser")
    league_list = soup.find_all(class_="cl-c")
    all_leagues = [_League.from_tag(lg) for lg in league_list]

    # Filter bad leagues to limit calls
    all_leagues = [lg for lg in all_leagues if not eg.is_bad_league(lg.league)]
    return all_leagues


def fetch_leagues(sport: leagues.Sport) -> List[_League]:
    all_leagues = _fetch_leagues_from_menu()
    return [lg for lg in all_leagues if lg.sport == sport and not eg.is_bad_league(lg.league)]


def _clean_mlb_team_name(team_name: str) -> str:
    # MLB has a special format and we need to map the acronyms
    # LAA (P Sandoval) -> Los Angeles Angels
    if team_name in ["Away Team Runs", "Home Team Runs"]:
        return team_name.replace("Team ", "")
    clean_team_name = re.sub(r"[^A-Za-z ]+", "", team_name).title().strip()
    if clean_team_name in MLB_ACCRONYM_MAP.values():
        return clean_team_name
    name = MLB_ACCRONYM_MAP.get(team_name[:3].strip())
    if not name:
        logger.error(red(f"Failed to map MLB team: {team_name}"))
        name = team_name
    return utils.clean_name(name, leagues.Sport.BASEBALL)


def _clean_event_name(event: str, sport: leagues.Sport, league_name: str) -> str:
    if league_name == "MLB Grand Pepperoni":
        event = "Home Runs vs Away Runs"
    if league_name == "NHL Grand Salami":
        event = "Home Goals vs Away Goals"
    sep = " v "
    if " vs " in event:
        sep = " vs "
    elif " @ " in event:
        sep = " @ "
    team1, team2 = [x.strip() for x in event.split(sep)]
    if "MLB" in league_name and sport == leagues.Sport.BASEBALL:
        return f"{_clean_mlb_team_name(team1)} vs {_clean_mlb_team_name(team2)}"

    team1 = utils.clean_name(team1, sport)
    team2 = utils.clean_name(team2, sport)
    return f"{team1} vs {team2}"


# TODO - pull this out to utils
def _async_fetch_urls(url_list: List[str]) -> List[requests.Response]:
    MAX_CONNECTIONS = 10
    results = []
    while url_list:
        time.sleep(0.3)
        sublist = url_list[:MAX_CONNECTIONS]
        del url_list[:MAX_CONNECTIONS]
        rs = (grequests.get(
            u, headers=eg.HEADERS, timeout=5, proxies=conf.EveryGame.PROXY.get_dict(conf.EveryGame.USE_PROXY)
        ) for u in sublist)
        results.extend(grequests.map(rs))
    return results


async def scrape_lines(commit: bool = True, all_sports: bool = False):
    """Scrape lines from EveryGames's website."""
    sports_to_scrape = _SPORTS_TO_SCRAPE
    if all_sports:
        sports_to_scrape += leagues.ADDITIONAL_SPORTS
    for sport in sports_to_scrape:
        scrape_sport(sport)
    return


def scrape_sport(sport: leagues.Sport):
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
        try:
            fetch_league_data(lg.league, resp, sport)
        except Exception as e:
            logger.error(f"Failed to fetch league data for {lg.league}: {e}")
    return


def fetch_league_data(
    league: str,
    resp: requests.Response,
    sport: leagues.Sport,
):
    if resp is None or not resp.ok:
        reason = resp.reason if resp else resp
        logger.error(f"Response not okay for league: {league}, {reason}")
        return
    soup = bs4.BeautifulSoup(resp.text, "html.parser")
    return _parse_data(sport, league, soup)


def _clean_league(league_name: str) -> str:
    return utils.clean_league_name((
        league_name
        .replace(" Lines", "")
        .replace("NCAAB", "NCAA")
        .replace("- Extra Games", "")
    ).strip())


def _parse_data(
    sport: leagues.Sport,
    league: str,
    soup: bs4.BeautifulSoup,
):
    with get_session() as session:
        num_events = 0
        sport_id = Sport.get_or_create(session, name=sport.capitalize(), commit=True, verbose=True).id
        section_names = [x.text.strip() for x in soup.find_all(class_="title-string")]
        sections = soup.find_all(class_="markettable")
        for section, section_name in zip(sections, section_names):
            for game in section.find_all(class_="onemarket"):
                start_time_str = game.find(class_="eventdatetime")["title"].replace("<br/>", " ")
                game_datetime = dt.datetime.strptime(start_time_str, '%m/%d/%Y %I:%M %p')
                if dt.datetime.utcnow() + dt.timedelta(hours=conf.MAX_EVENT_START_OFFSET_HOURS) < game_datetime:
                    continue

                num_events += 1
                href = game.find(class_="seeall")["href"]
                event_name = game.find(class_="cl-ttl").text.strip().replace("\n", " vs ").replace(" v ", " vs ")
                event_name = _clean_event_name(event_name, sport, league)
                team1_name, team2_name = event_name.split(" vs ")
                team1 = Team.get_or_create(session, commit=True, verbose=True, name=team1_name, sport_id=sport_id)
                team2 = Team.get_or_create(session, commit=True, verbose=True, name=team2_name, sport_id=sport_id)
                new_event = Event.get_or_create(
                    session,
                    verbose=True,
                    commit=True,
                    start_date=game_datetime,
                    sport_id=sport_id,
                    team1_id=team1.id,
                    team2_id=team2.id,
                )
                if not new_event.name:
                    new_event.name = event_name
                if not new_event.league:
                    new_event.league = _clean_league(league)
                new_event.everygame_link = eg.BASE_URL + href
                session.commit()

    logger.debug(f"{sport.capitalize()} - {league}: Parsed {num_events} events")
    return


async def find_event_lines(
    session: Session,
    event: Event,
    alert: PodAlert,
    only_return_profitable: bool = False,
    commit: bool = False,
) -> List[Line]:
    if not conf.EveryGame.IS_ACTIVE:
        return []
    output = []
    lines = await get_event_lines(session, event, commit=commit)
    # if check all lines
    all_alerts = await pod_scraper.get_event_data(alert.pod_event_id)
    for alt_alert in all_alerts:
        matches = get_matching_lines(lines, alt_alert, logger, only_return_profitable, print_alert=False)
        output.extend([(match, alt_alert) for match in matches])
    #output.extend(get_matching_lines(lines, alert, logger, only_return_profitable))
    # Sort by EV
    output = sorted(
        output, key=lambda x: x[1].bet_limit, reverse=True
    )
    return output


async def get_event_lines(
    session: Session,
    event: Event,
    commit: bool = False,
    ignore_time_filter: bool = False,
    all_lines: bool = False,
) -> List[Line]:
    """Get lines for an event."""
    if event.everygame_link is None:
        return []
    book = Book.get_by_name(session, eg.SITE_NAME)
    try:
        event_soup = get_event_data(event.everygame_link)
    except Exception as e:
        logger.error(f"Failed to get event data for {event.everygame_link}: {e}")
        return []
    if event_soup is None:
        return []
    return parse_lines(
        session, event_soup, event, book, all_lines=all_lines,
        commit=commit, verbose=False, ignore_time_filter=ignore_time_filter
    )


@cachetools.func.ttl_cache(maxsize=conf.CACHE_MAX_SIZE, ttl=conf.CACHE_TTL)
def get_event_data(web_url: str) -> Optional[bs4.BeautifulSoup]:
    """Get lines for a specific event."""
    resp = requests.get(web_url, headers=eg.HEADERS, proxies=conf.EveryGame.PROXY.get_dict(conf.EveryGame.USE_PROXY))
    if resp.status_code != 200:
        raise ValueError(f"Failed [{resp.status_code}] ({resp.reason}) to get event lines for {web_url}")
    return bs4.BeautifulSoup(resp.text, "html.parser")


def _get_period_and_market(market_name: str, sport: leagues.Sport) -> tuple[str, str]:
    # market = market_name
    period = "Game"
    if "1st Half" in market_name:
        period = "1H"
    elif "2nd Half" in market_name:
        period = "2H"
    elif "1st" in market_name:
        period = "Q1"
    elif "2nd" in market_name:
        period = "Q2"
    elif "3rd" in market_name:
        period = "Q3"
    elif "4th" in market_name:
        period = "Q4"
    return period, utils.clean_market(market_name, sport, verbose=2)


def _get_line_name(name: str, market_name: str, sport: leagues.Sport) -> str:
    name = name.replace("1st Half", "").strip()
    if market_name == const.Market.TOTAL:
        return "Over" if "over" in name.lower() else "Under"
    elif market_name == const.Market.SPREAD:
        # Remove the trailing spread from name.
        # Example: "New Mexico State +9.5" -> "New Mexico State"
        name = name.rsplit(" ", 1)[0]
    return utils.clean_name(name, sport)


def parse_lines(
    session: Session,
    soup: bs4.BeautifulSoup,
    match_event: Event,
    book: Book,
    commit: bool = True,
    verbose: bool = False,
    ignore_time_filter: bool = False,
    all_lines: bool = False,
) -> List[Line]:
    output = []
    if soup.find(class_="generic-error-container"):
        err_msg = soup.find(class_="generic-error-container").find("h1").text.strip()
        logger.info(f"Error message on page: '{err_msg}'")
        if err_msg == "This bet offer is closed.":
            return output
    # First make sure the game is within the next few hours
    try:
        event_datetime_txt = soup.find(class_='eventdatetime')["title"].strip().replace("<br/>", "T")
        event_datetime = dt.datetime.strptime(event_datetime_txt, "%m/%d/%YT%I:%M %p")
        if not ignore_time_filter and event_datetime > dt.datetime.utcnow() + dt.timedelta(hours=16):
            logger.warning(f"Event {match_event.name} is too far in the future {event_datetime}. Skipping.")
            return output
    except:
        logger.error(f"Failed to parse event datetime for {soup.find(class_='eventdatetime')}")
        return output
    sport = leagues.Sport(match_event.sport.name.upper())
    sections = soup.find_all(class_="markettable")
    for section in sections:
        colnames = [
            x.text.strip() for x in section.find(class_="thead").find_all(class_="res2")
            #if 'hidden' not in x.get("class")
        ]
        if not colnames:
            colnames = [
                x.text.strip() for x in section.find(class_="thead").find_all(class_="res3")
                #if 'hidden' not in x.get("class")
            ]
        if not colnames:
            colnames = [
                x.text.strip() for x in section.find(class_="thead").find_all(class_="res5")
                #if 'hidden' not in x.get("class")
            ]
        has_draw = "X" in colnames or "12" in colnames
        if "Money Line" in colnames:
            # This needs a different parser...
            return _parse_special_lines(session, section, match_event, book, commit=commit, verbose=verbose)
        rows = section.find_all(class_="onemarket")
        for row in rows:
            row_market = row.get("data-mt-nm")
            period, market_name = _get_period_and_market(row_market, sport)
            if not market_name:
                continue
            if market_name in [const.Market.TEAM_TO_SCORE_FIRST, const.Market.TEAM_TO_SCORE_LAST]:
                has_draw = False

            # For Soccer and non-NHL hockey, all "Game" periods are actually "Reg"
            # https://sports.everygame.eu/en/content/rules
            if (
                sport in [leagues.Sport.SOCCER, leagues.Sport.HOCKEY]
                and period == "Game"
                and match_event.league != "NHL"
            ):
                period = "Reg"
            columns = row.find_all(class_="res2") or row.find_all(class_="res3")
            for col in columns:
                line_name_raw = col.find(class_="tablebutton").get("title")
                if market_name == const.Market.DOUBLE_CHANCE:
                    # DoubleChance has 2 moneyline outcomes split by "or"/"Or"
                    names = line_name_raw.strip().replace(" or ", " Or ").split(" Or ")
                    line_name = (
                        f"{utils.clean_name(names[0].strip(), sport)} or {utils.clean_name(names[1].strip(), sport)}"
                    )
                else:
                    if "MLB" in match_event.league:
                        if market_name == const.Market.TOTAL:
                            line_name = "Over" if "over" in line_name_raw.lower() else "Under"
                        else:
                            line_name = _clean_mlb_team_name(line_name_raw)
                    else:
                        line_name = _get_line_name(line_name_raw, market_name, sport)
                line_id = col.find(class_="bs")["data-o-id"]
                value = col.find(class_="bs").get("data-o-pts", "0")
                last_odds = int(col.find(class_="odds")["data-o-cnt"])
                dec_odds = col.find(class_="odds")["data-o-dec"]
                # Soccer spreads are off by 0.5, so +1->+0.5 and -1->-1.5
                if sport == leagues.Sport.SOCCER and market_name == const.Market.SPREAD:
                    value = float(value) - 0.5

                if commit:
                    new_line = Line.get_or_create(
                        session,
                        verbose=verbose,
                        book_id=book.id,
                        event_id=match_event.id,
                        period=period,
                        market=market_name,
                        name=line_name,
                        has_draw_line=has_draw,
                        outcome_id=line_id,
                        commit=commit,
                    )
                else:
                    new_line = Line(
                        book_id=book.id,
                        event_id=match_event.id,
                        period=period,
                        market=market_name,
                        name=line_name,
                        has_draw_line=has_draw,
                        outcome_id=line_id,
                    )
                new_line.last_odds = last_odds
                new_line.price_id = dec_odds
                new_line.value = float(value)
                if commit:
                    session.commit()
                else:
                    new_line.book = book
                    new_line.event = match_event
                output.append(new_line)
                if conf.PRINT_ALL_LINES:
                    logger.debug(f"  - {new_line}")
    return output


def _parse_special_lines(
    session: Session,
    section: bs4.Tag,
    match_event: Event,
    book: Book,
    commit: bool = False,
    verbose: bool = False,
) -> List[Line]:
    output = []
    sport = leagues.Sport(match_event.sport.name.upper())
    colnames = [
        x.text.strip() for x in section.find(class_="thead").find_all(class_="res2")
        if 'hidden' not in x.get("class")
    ]
    if not colnames:
        colnames = [
            x.text.strip() for x in section.find(class_="thead").find_all(class_="res3")
            if 'hidden' not in x.get("class")
        ]
    if not colnames:
        colnames = [
            x.text.strip() for x in section.find(class_="thead").find_all(class_="res5")
            if 'hidden' not in x.get("class")
        ]
    colnames = [utils.clean_market(c, sport, verbose=2) for c in colnames]
    colnames_double = []
    _ = [colnames_double.extend([x ,x]) for x in colnames]
    for period_section in section.find_all(class_="onemarket"):
        period = utils.clean_period_name(period_section.get("data-mt-nm"))
        for button, market_name in zip(
            period_section.find_all(class_="tablebutton"),
            colnames_double,
        ):

            if "MLB" in match_event.league:
                if market_name == const.Market.TOTAL:
                    line_name = "Over" if "over" in button["title"].lower() else "Under"
                else:
                    line_name = _clean_mlb_team_name(button["title"])
            else:
                line_name = _get_line_name(button["title"], market_name, sport)
            line_id = button.find(class_="bs")["data-o-id"]
            value = float(button.find(class_="bs").get("data-o-pts", 0.0))
            last_odds = int(button.find(class_="odds")["data-o-cnt"])
            if commit:
                new_line = Line.get_or_create(
                    session,
                    verbose=verbose,
                    book_id=book.id,
                    event_id=match_event.id,
                    period=period,
                    market=market_name,
                    name=line_name,
                    has_draw_line=False,
                    outcome_id=line_id,
                    commit=commit,
                )
            else:
                new_line = Line(
                    book_id=book.id,
                    event_id=match_event.id,
                    period=period,
                    market=market_name,
                    name=line_name,
                    has_draw_line=False,
                    outcome_id=line_id,
                )

            new_line.last_odds = last_odds
            new_line.value = value
            if commit:
                session.commit()
            else:
                new_line.book = book
                new_line.event = match_event
            output.append(new_line)
            if conf.PRINT_ALL_LINES:
                logger.debug(f"  - {new_line}")

    return output


if __name__ == "__main__":
    import sys
    match_name = sys.argv[1]
    try:
        commit = sys.argv[2] == "commit"
    except IndexError:
        commit = False
    # find events matching name and get lines
    conf.PRINT_ALL_LINES = True
    with get_session() as session:
        events = session.query(Event).filter(
            Event.name.ilike(f"%{match_name}%"),
            Event.everygame_link.isnot(None),
            Event.start_date > dt.datetime.utcnow(),
        ).all()
        for event in events:
            print(event)
            lines = asyncio.get_event_loop().run_until_complete(get_event_lines(session, event, commit=commit))

