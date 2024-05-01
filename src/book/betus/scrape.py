"""Scrape data from Bovada's website."""
import dataclasses as dc
import datetime as dt
import functools
import time
from typing import List, Optional

import bs4
import cachetools.func
import grequests
import pytz
import requests
from sqlalchemy.orm import Session

from src import leagues, utils
from src import global_config as conf
from src.bet.utils import red, yellow
from src.book.betus import logger
from src.book.betus import core as bu
from src.book.betus.parse_lines import parse_lines
from src.db import get_session, Sport, Event, Team, PodAlert, Book, get_matching_lines, Line
from src.utils.proxy import get_smart_proxy_dict

_USE_PROXY = False
_ASYNC_CALLS = False
_LEAGUE_MENU_IDX = 0

_SPORTS_TO_SCRAPE = [
    # POD sports
    leagues.Sport.FOOTBALL,
    leagues.Sport.VOLLEYBALL,
    leagues.Sport.HANDBALL,
    leagues.Sport.TENNIS,
    leagues.Sport.MMA,
    leagues.Sport.BASKETBALL,
    leagues.Sport.HOCKEY,
    leagues.Sport.SOCCER,
    leagues.Sport.BASEBALL,
]


@dc.dataclass
class MenuLeague:
    name: str
    href: str
    sport: leagues.Sport


# def _async_fetch_urls(url_list: List[str]) -> List[requests.Response]:
#     MAX_CONNECTIONS = 1
#     results = []
#     while url_list:
#         time.sleep(0.5)
#         sublist = url_list[:MAX_CONNECTIONS]
#         del url_list[:MAX_CONNECTIONS]
#         if _USE_PROXY:
#             rs = (grequests.get(u, headers=bu.HEADERS, proxies=get_smart_proxy_dict(), timeout=8) for u in sublist)
#         else:
#             rs = (grequests.get(u, headers=bu.HEADERS, timeout=8) for u in sublist)
#         results.extend(grequests.map(rs))
#     return results


@functools.lru_cache
def _fetch_menu_soup() -> bs4.BeautifulSoup:
    proxies = {}
    if _USE_PROXY:
        proxies = get_smart_proxy_dict()
    resp = requests.get(bu.URL.format("nhl"), headers=bu.HEADERS, proxies=proxies)

    if not resp.ok:
        logger.error(f"Response Not okay: {resp.reason}")
        raise Exception(f"Response Not okay: {resp.reason}")

    return bs4.BeautifulSoup(
        resp.text.replace('class="col-3 p-0', 'class="g-ln col-3 p-0'),
        "html.parser",
    )


def fetch_leagues() -> List[MenuLeague]:
    """Fetch all the leagues for a given sport."""
    output = []
    for sport in _SPORTS_TO_SCRAPE:
        sport_name = bu.SPORT_NAME_LOOKUP.get(sport, sport.capitalize()).replace(" ", "-")
        soup = _fetch_menu_soup()
        sport_list = soup.find(class_=sport_name)
        if sport_list is None:
            logger.error(f"Failed to find list for Sport={sport}, sport_name={sport_name}")
            continue
        league_list = sport_list.find_all('li')
        for lg in league_list:
            league_name = lg.a.text.strip()
            league_href = lg.a['href']
            if bu.is_bad_league(league_name):
                continue
            output.append(MenuLeague(
                name=league_name,
                href=league_href,
                sport=sport,
            ))
    return output


def scrape_lines(commit: bool = True):
    """Scrape lines from BetUS's website."""
    with get_session() as session:
        _scrape_lines(session)
        if commit:
            session.commit()
            logger.info("Committed all lines to the database")
    return


def _scrape_lines(session: Session):
    """Scrape leagues until we get a too many requests."""
    # Fetch all leagues
    global _LEAGUE_MENU_IDX
    logger.info(f"Scraping BetUS lines - League Index: {_LEAGUE_MENU_IDX}")
    league_list = fetch_leagues()
    i = 0
    while _LEAGUE_MENU_IDX < len(league_list):
        i+= 1
        # if i > 30:
        #     # Only do 30 each time to avoid getting blocked
        #     return
        time.sleep(0.4)
        resp = requests.get(bu.BASE_URL.format(league_list[_LEAGUE_MENU_IDX].href), headers=bu.HEADERS)
        if resp.status_code == 429:
            logger.error(f"Error: {resp.status_code} Too many requests")
            time.sleep(1)
            return
        fetch_league_data(
            session,
            league_list[_LEAGUE_MENU_IDX].name,
            resp,
            league_list[_LEAGUE_MENU_IDX].sport,
        )
        _LEAGUE_MENU_IDX += 1
    # Reset to 0 if we get to the end
    _LEAGUE_MENU_IDX = 0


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
    team0_raw = game_data[0]['Team']
    team1_raw = game_data[1]['Team']
    # Remove " Alt" from end of team name
    if team0_raw.endswith(" Alt"):
        team0_raw = team0_raw[:-4]
    if team1_raw.endswith(" Alt"):
        team1_raw = team1_raw[:-4]
    team0 = utils.clean_name(team0_raw, sport)
    team1 = utils.clean_name(team1_raw, sport)
    return f"{team0} vs {team1}"


def _parse_data(
    session: Session,
    sport: leagues.Sport,
    league: str,
    soup: bs4.BeautifulSoup,
):
    est_tz = pytz.timezone('US/Eastern')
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
            game_time = game.find(class_="time").text.strip()
            date_part = dt.datetime.strptime(game_date, '%a, %b %d, %Y').date()
            time_part = dt.datetime.strptime(game_time, "%I:%M%p").time()
            game_datetime_est = est_tz.localize(dt.datetime.combine(date_part, time_part))
            # Convert from EST to UTC
            game_datetime = game_datetime_est.astimezone(pytz.utc).replace(tzinfo=None)
            if dt.datetime.utcnow() + dt.timedelta(hours=conf.MAX_EVENT_START_OFFSET_HOURS) < game_datetime:
                continue
            num_events += 1
            game_link = game.find(class_="link-markets")["href"]
            bet_text = [r.text.strip() for r in game.find_all(class_="g-ln")]
            game_lines = parse_lines(bet_text)
            # Check for bad team names to skip
            if _is_bad_team_name(game_lines[0]['Team']):
                continue
            event_name = _get_event(game_lines, sport)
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
                new_event.league = league
            new_event.betus_link = bu.BASE_URL.format(game_link)
            session.commit()

    logger.debug(f"{sport.capitalize()} ({league}): Parsed {num_events} events")
    return output


def _is_bad_team_name(team_name: str) -> bool:
    if (
        "to Lift the Cup" in team_name
        or "to Win 3rd Place" in team_name
        or "To Qualify" in team_name
    ):
        return True
    return False


def get_league_url_from_event_url(event_url: str) -> str:
    # Remove the last character because it might be a '/' and split on the last '/'
    return event_url[:-1].rsplit("/", 1)[0]


def find_event_lines(
    session: Session,
    event: Event,
    alert: PodAlert,
    only_return_profitable: bool = False,
) -> List[Line]:
    lines = get_event_lines(session, event, alert)
    return get_matching_lines(lines, alert, logger, only_return_profitable=only_return_profitable)


def get_event_lines(
    session: Session,
    event: Event,
    **kwargs,
) -> List[Line]:
    if event.betus_link is None:  # Only support Game right now.
        return []
    book = Book.get_by_name(session, bu.SITE_NAME)
    league_url = get_league_url_from_event_url(event.betus_link)
    try:
        soup = get_event_data(league_url)
    except Exception as e:
        logger.error(red(f"Failed to get event data for {league_url}: {e}"))
        return []
    return parse_event_lines(session, soup, event, book)


@cachetools.func.ttl_cache(maxsize=conf.CACHE_MAX_SIZE, ttl=conf.CACHE_TTL)
def get_event_data(web_url: str) -> bs4.BeautifulSoup:
    """Get lines for a specific event."""
    proxies = {}
    if _USE_PROXY:
        proxies = get_smart_proxy_dict()
    resp = requests.get(web_url, headers=bu.HEADERS, proxies=proxies)
    if not resp.ok:
        raise Exception((f"Failed to fetch event link: {resp.reason} - {resp.text[:300]}"))

    return bs4.BeautifulSoup(resp.text, "html.parser")


def _get_value(text: str) -> str:
    """
    Convert "½" to ".5"
    Convert "pk" to "0"
    Convert "2, 2½" to "2.25"

    """
    text = text.replace("½", ".5").replace("pk", "0")
    if "," in text:
        text = str(sum([float(x.strip()) for x in text.split(",")]) / 2)
    return text


def _parse_market_line_odds(game_data: List[dict]) -> List[tuple]:
    output = []
    for row in game_data:
        for bet_type in ["Spread", "MoneyLine", "Total"]:
            output.append(
                (
                    bet_type,
                    row[bet_type].get("line"),
                    row[bet_type].get("value"),
                    row[bet_type].get("odds"),
                ),
            )
    return output


def parse_event_lines(
    session: Session,
    soup: bs4.BeautifulSoup,
    match_event: Event,
    book: Book,
) -> List[Line]:
    output = []
    sport = leagues.Sport(match_event.sport.name.upper())
    blocks = soup.find_all(id="game-block")
    if not blocks:
        blocks = soup.find_all(class_="game-block")
    for block in blocks:
        games = block.find_all(class_="normal")
        for game in games:
            bet_text = [r.text.strip().replace("pk", "0").replace("Ev", "+100") for r in game.find_all(class_="col-3")]
            game_lines = parse_lines(bet_text)
            event_name = _get_event(game_lines, sport)
            if event_name.split(" vs ")[0] not in match_event.name:
                # logger.info(f"Skipping event: {event_name} != {match_event.name}")
                continue

            has_draw = "Draw" in bet_text
            period = "Game"  # Only game right now. Need to click to get other periods...
            # All soccer is also "Reg" only
            # https://www.betus.com.pa/rules/sportsbook/soccer/
            if sport == leagues.Sport.SOCCER and period == "Game":
                period = "Reg"
            parsed_data = _parse_market_line_odds(game_lines)
            for row in parsed_data:
                if row[3] in ["", "0", 0, None]:
                    # This means it isn't a valid bet
                    continue

                market_name = utils.clean_market(row[0], sport)
                line_name = utils.clean_name(row[1], sport)
                value = row[2]
                last_odds = row[3]
                new_line = Line(
                    book_id=book.id,
                    event_id=match_event.id,
                    period=period,
                    market=market_name,
                    last_odds=last_odds,
                    value=value,
                    name=line_name,
                    has_draw_line=has_draw and market_name == "MoneyLine",
                )
                new_line.book = book
                new_line.event = match_event
                output.append(new_line)
                if conf.PRINT_ALL_LINES:
                    logger.debug(f"  - {new_line}")
    return output


def parse_event_lines_for_event_url(
    session: Session,
    soup: bs4.BeautifulSoup,
    match_event: Event,
    book_id: int,
    verbose: bool = True,
) -> List[Line]:
    """Parse lines for event."""
    output = []
    sport = leagues.Sport(match_event.sport.name.upper())
    # Assume each section is a different market
    sections = soup.find_all(class_="main-markets-container")
    for section in sections:
        title = section.find(class_="main-markets-title").text.strip()
        if "Team Total" in title or "Corners" in title:
            continue
        has_draw = "Draw" in [x.text.strip() for x in section.find_all(class_="team-name")]
        period = "Game"  # Only game right now. Need to click to get other periods...
        market_name = utils.clean_market(title, sport)
        items = section.find_all(class_="main-markets-component")
        for idx, item in enumerate(items):
            line_id = item["id"]
            text = item.find(class_="team-name").text.strip()
            last_odds = item.find(class_="team-bet").text.strip().replace("pk", "100").replace("Ev", "100")
            if market_name == "MoneyLine":
                line_name = utils.clean_name(text, sport)
                value = "0"
            elif market_name == "Spread":
                # text is the spread value and the line is the team-name headers.
                line_name = utils.clean_name(section.find(class_=f"team-name-{idx+1}").text.strip(), sport)
                value = _get_value(text)
            elif market_name == "Total":
                # Looks like "Under 145" or "Over 145"
                line_name, value = text.replace("pk", "0").split(" ", 1)
                value = _get_value(value)
            else:
                logger.error(yellow(f"Unknown market: {market_name}"))
                continue

            new_line = Line.get_or_create(
                session,
                verbose=verbose,
                book_id=book_id,
                event_id=match_event.id,
                period=period,
                market=market_name,
                name=line_name,
                has_draw_line=has_draw,
                outcome_id=line_id,
            )
            new_line.last_odds = int(last_odds)
            if value:
                new_line.value = value
            output.append(new_line)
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
            lines = get_event_lines(session, event)
