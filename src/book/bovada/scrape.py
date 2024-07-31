"""Scrape data from Bovada's website."""
import asyncio
import dataclasses as dc
import datetime as dt
import cachetools.func

import time
from typing import List

import grequests
import requests
from sqlalchemy.orm import Session

from src import leagues, utils, const
from src.bet.utils import red
from src.pod import pod_scraper
from src.utils import odds
from src import global_config as conf
from src.book.bovada import logger
from src.book.bovada import core as bv
from src.db import get_session, Book, Sport, Event, Line, Team, PodAlert, get_matching_lines

_SCRAPE_LINES = False
_BATCH_SIZE = 500

_SPORTS_TO_SCRAPE = [
    # POD sports
    leagues.Sport.SOCCER,
    leagues.Sport.TENNIS,
    leagues.Sport.HOCKEY,
    leagues.Sport.BASKETBALL,
    leagues.Sport.VOLLEYBALL,
    leagues.Sport.HANDBALL,
    leagues.Sport.FOOTBALL,
    leagues.Sport.MMA,
    leagues.Sport.BASEBALL,
]

_GOOD_API_MARKETS = [
    "Game Lines",
    "Game Spreads/Totals",
    "Alternate Lines",
]


_GOOD_MARKETS = [
    "Total Points  - First Half",
    "Total Goals O/U  - First Half",
    "Total Goals O/U  - 1st Period",
    "Total Goals O/U  - 2nd Period",
    "Total Goals O/U  - 3rd Period",
]


@dc.dataclass
class League:
    sport: leagues.Sport
    link: str
    name: str
    num_events: int


def _get_url(sport: leagues.Sport, offset: int = 0, limit: int = _BATCH_SIZE) -> str:
    # TODO - can also add this for time limit offset: "&startTimeLimit=360", 360 = 6 hours
    url_params = bv.URL_PARAMS[sport]
    return bv.BASE_URL_W_OFFSET.format(
        sport_name="/".join(url_params),
        event_limit=limit,
        event_offset=offset,
    )


def fetch_league_list(sport: leagues.Sport) -> List[League]:
    """Fetch list of leagues for a sport."""
    url = bv.LEAGUE_LIST_URL.format(sport.name.lower())
    if sport == leagues.Sport.MMA:
        url = bv.LEAGUE_LIST_URL.format("ufc-mma")
    resp = requests.get(
        url,
        headers=bv.HEADERS,
        proxies=conf.Bovada.PROXY.get_dict(conf.Bovada.USE_PROXY),
        verify=False,
    )
    if not resp.ok:
        logger.error(f"Failed to get leagues for {sport}")
        return []
    json_data = resp.json()
    return [
        League(
            sport=sport,
            link=group["link"][1:],  # Ignore first '/'
            name=group["description"],
            num_events=group["numEvents"],
        ) for group in json_data["children"]
    ]


def _fetch_num_events(sport: leagues.Sport) -> int:
    """Fetch number of events for a sport."""
    time.sleep(0.2)
    url = bv.INFO_URL.format(sport.name.lower().replace("_", "-"))
    if sport == leagues.Sport.MMA:
        url = bv.INFO_URL.format("ufc-mma")
    resp = requests.get(
        url,
        headers=bv.HEADERS,
        proxies=conf.Bovada.PROXY.get_dict(conf.Bovada.USE_PROXY),
        verify=False,
    )
    if not resp.ok:
        logger.error(f"Failed to get data for {sport} - {resp.status_code} - {resp.reason} - {url}")
        return 500
    json_data = resp.json()
    try:
        return json_data["current"]["numEvents"]
    except:
        print(f"Bad data: {json_data}")
        raise ZeroDivisionError


def _fetch_data(url) -> requests.Response:
    """Fetch data for a list of sports."""
    return requests.get(
        url,
        headers=bv.HEADERS,
        proxies=conf.Bovada.PROXY.get_dict(conf.Bovada.USE_PROXY),
        verify=False,
    )


async def scrape_lines(commit: bool = True, all_sports: bool = False) -> List[Line]:
    """Scrape lines from Bovada's website."""
    output = []
    sports_to_scrape = _SPORTS_TO_SCRAPE
    if all_sports:
        sports_to_scrape += leagues.ADDITIONAL_SPORTS
    for sport in sports_to_scrape[::-1]:
        output.extend(scrape_sport(sport))
    return output


def scrape_sport(
    sport: leagues.Sport,
) -> List[Line]:
    """Scrape lines for a specific sport."""
    all_events = []
    if sport == leagues.Sport.GOLF:
        # TODO - fix golf
        return all_events
    with get_session() as session:
        book = Book.get_by_name(session, name=bv.SITE_NAME)
        num_events = _fetch_num_events(sport)
        logger.debug(f"{sport.capitalize()}: {num_events} events")
        offset = 0
        while offset < num_events + _BATCH_SIZE/2:
            time.sleep(0.2)
            all_events.extend(_scrape_sport(session, book, sport, offset))
            offset += _BATCH_SIZE
        # If soccer, also scrape leagues because it'll miss things
        if sport == leagues.Sport.SOCCER:
            time.sleep(0.2)
            all_events.extend(_scrape_by_league(session, book, sport))
    return all_events


def _scrape_by_league(session: Session, book: Book, sport: leagues.Sport) -> List[Line]:
    """Scrape lines for a specific sport."""
    league_list = fetch_league_list(sport)
    all_events = []
    for league in league_list:
        all_events.extend(_scrape_league(session, book, sport, league))
    return all_events


def _scrape_league(
    session: Session,
    book: Book,
    sport: leagues.Sport,
    league: League,
) -> List[Line]:
    logger.debug(f"{sport.capitalize()}: [{league.name}] Parsing {league.num_events} events")
    resp = _fetch_data(bv.BASE_URL.format(league.link))
    if resp is None or not resp.ok:
        logger.error(f"{sport.capitalize()}:\t[{league.name}] Failed to get data")
        return []
    json_data = resp.json()
    return _parse_json_data(session, book, sport, json_data)


def _scrape_sport(
    session: Session,
    book: Book,
    sport: leagues.Sport,
    offset: int,
) -> List[Line]:
    logger.debug(f"{sport.capitalize()}: Parsing events {offset}-{offset+_BATCH_SIZE}")
    resp = _fetch_data(_get_url(sport, offset))
    if resp is None or not resp.ok:
        logger.error(f"{sport.capitalize()}: Failed to get data")
        return []
    json_data = resp.json()
    return _parse_json_data(session, book, sport, json_data)


def _parse_league_name(group: dict, sport: leagues.Sport) -> str:
    league_region = ""
    if sport == leagues.Sport.BOXING:
        league_fixed = sport.capitalize()
    else:
        league_region = [
            row["description"] for row in group["path"][::-1] if row["type"] in ["COUNTRY"]
        ]
        league_region = league_region[0] + " " if league_region else ""
        try:
            # Find Olympics
            olympic_league = [
                row["description"] for row in group["path"][::-1] if row["type"] in ["TOUR"]
            ][0]
            if "olympic" in olympic_league.lower():
                return "Olympic"
        except:
            pass
        try:
            # Grab last league or tournament in the path
            league_fixed = [
                row["description"] for row in group["path"][::-1] if row["type"] in ["TOURNAMENT", "LEAGUE"]
            ][0]
        except:
            league_fixed = sport.capitalize()
    if league_fixed == "Grand Salami":
        if sport == leagues.Sport.HOCKEY:
            return "NHL"
        elif sport == leagues.Sport.BASEBALL:
            return "MLB"
        else:
            logger.info(red(f"Unknown Grand Salami sport: {sport}"))
    return utils.clean_league_name(
        league_region + league_fixed.replace("College Basketball", "NCAA").replace("College Football", "NCAAF")
    )


def _parse_json_data(
    session: Session,
    book: Book,
    sport: leagues.Sport,
    json_data: dict,
) -> List[Line]:
    """Parse the events and lines and add to DB."""
    output = []
    # Map boxing to MMA
    sport_name = sport.capitalize() if sport != leagues.Sport.BOXING else "MMA"
    sport_id = Sport.get_or_create(session, name=sport_name, commit=True, verbose=True).id
    # _debug(f"Parsing {len(json_data)} leagues for sport {sport.capitalize()}")
    num_events = 0
    for group in json_data:
        league = _parse_league_name(group, sport)
        if (
            "Series Prices" in league
            or "Series Betting" in league
        ):
            continue
        for event_data in group["events"]:
            if sport == leagues.Sport.GOLF and "Match-Up" not in event_data["description"]:
                continue
            game_datetime = dt.datetime.utcfromtimestamp(event_data["startTime"] / 1000)
            if dt.datetime.utcnow() + dt.timedelta(hours=conf.MAX_EVENT_START_OFFSET_HOURS) < game_datetime:
                continue
            num_events += 1
            event_name = utils.clean_event_name(
                event_data["description"].replace("Tournament Match-Up -", "").strip(), sport
            )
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
                bovada_event_id=str(event_data["id"]),
            )
            new_event.league = league
            bv_link = bv.WEBSITE_URL.format(event_data.get("link"))
            if new_event.bovada_link is not None and new_event.bovada_link != bv_link:
                logger.info(
                    f"Updated link for {new_event.name}: "
                    f"{new_event.bovada_link.split('-')[-1]} -> "
                    f"{bv_link.split('-')[-1]}"
                )
            new_event.bovada_link = bv_link
            # Update the teams and event name in case of updates to the mapping
            new_event.team1 = team1
            new_event.team2 = team2
            if new_event.name is not None and new_event.name != event_name:
                logger.info(f"Updating event: '{new_event.name}' -> '{event_name}'")
            new_event.name = event_name
            session.add(new_event)
            session.commit()
            session.refresh(new_event)
            if _SCRAPE_LINES:
                output.extend(parse_lines(session, event_data, new_event, book))
    logger.debug(f"{sport.capitalize()}: Parsed {num_events} events")
    return output


def parse_lines(
    session: Session,
    event_data: dict,
    match_event: Event,
    book: Book,
    commit: bool = False,
    verbose: bool = True,
    all_lines: bool = True,
) -> List[Line]:
    output = []
    sport = leagues.Sport(match_event.sport.name.upper())
    markets_data = []
    [
        markets_data.extend(m["markets"]) for m in event_data["displayGroups"]
        if all_lines or m["description"] in _GOOD_API_MARKETS
    ]
    for market_data in markets_data:
        betting_status = market_data.get("status", "O")  # O = Open, S = Suspended
        if betting_status != "O":
            # logger.debug(f"Skipping market: {market_data['description']} - {betting_status}")
            continue
        outcome_names = [line["description"] for line in market_data["outcomes"]]
        has_draw_line = (
            "3-Way" in market_data["description"]
            # or "No Goal" in outcome_names
            or "Tie" in outcome_names
            or "Draw" in outcome_names
        )
        market_name = utils.clean_market(market_data["description"], sport, verbose=2)
        if not market_name:
            # logger.info(f"Skipping market: {market_data['description']}")
            continue
        period = utils.clean_period_name(market_data.get("period", {}).get("description"))
        for line in market_data["outcomes"]:
            line_status = line.get("status", "O")
            if line_status != "O":
                # logger.debug(f"Skipping market: {market_data['description']} - '{line_status}'")
                continue
            try:
                if market_name == const.Market.DOUBLE_CHANCE:
                    if sport == leagues.Sport.MMA:
                        continue
                    # DoubleChance has 2 moneyline outcomes split by "/"
                    names = (
                        line["description"]
                        .replace("- REG", "")
                        .replace("/ Tie", "/ Draw")
                        .replace("- 1H", "")
                        .strip()
                        .split(" / ")
                    )
                    line_name = (
                        f"{utils.clean_name(names[0].strip(), sport)} or {utils.clean_name(names[1].strip(), sport)}"
                    )
                else:
                    if sport == leagues.Sport.MMA:
                        line_name = utils.clean_name(line["description"].split(" by ")[0].strip(), sport)
                    else:
                        line_name = utils.clean_name(line["description"].strip(), sport)
            except Exception as e:
                logger.error(f"Bad line data: {line} - {e}")
                continue
            handicap2 = line["price"].get("handicap2", "")
            if handicap2:
                handicap = str((float(line["price"].get("handicap", "")) + float(handicap2)) / 2)
            else:
                handicap = float(line["price"].get("handicap", 0.0))
            odds_american = odds.guess_odds_type_to_american(line["price"]["american"])
            if commit:
                new_line = Line.get_or_create(
                    session,
                    verbose=verbose,
                    book_id=book.id,
                    event_id=match_event.id,
                    period=period,
                    market=market_name,
                    name=line_name,
                    has_draw_line=has_draw_line,
                    outcome_id=line["id"],
                    commit=commit,
                )
            else:
                new_line = Line(
                    book_id=book.id,
                    event_id=match_event.id,
                    period=period,
                    market=market_name,
                    name=line_name,
                    has_draw_line=has_draw_line,
                    outcome_id=line["id"],
                )
            new_line.last_odds = odds_american
            new_line.price_id = line["price"]["id"]
            new_line.value = handicap
            if commit:
                session.commit()
            else:
                new_line.book = book
                new_line.event = match_event
            output.append(new_line)
            if conf.PRINT_ALL_LINES:
                logger.debug(f"  - {new_line}")
    return output


@cachetools.func.ttl_cache(maxsize=conf.CACHE_MAX_SIZE, ttl=conf.CACHE_TTL_SHORT)
def get_event_data(web_url: str) -> list:
    """Get lines for a specific event."""
    # logger.debug(f"url not cached: {web_url}")
    url = bv.EVENT_URL.format(web_url.split("sports/")[-1])
    resp = requests.get(
        url,
        headers=bv.HEADERS,
        cookies=bv.get_cookies_with_auth(),
        proxies=conf.Bovada.PROXY.get_dict(conf.Bovada.USE_PROXY),
    )
    if resp.status_code != 200:
        raise ValueError(f"({resp.reason}) {url.split('/')[-1]}")
    return resp.json()


async def find_event_lines(
    session: Session,
    event: Event,
    alert: PodAlert,
    only_return_profitable: bool = False,
    commit: bool = False,
) -> List[Line]:
    output = []
    if not conf.Bovada.IS_ACTIVE or not conf.Bovada.IS_BETTING_ACTIVE:
        return output
    lines = await get_event_lines(session, event, commit=commit)
    # if check all lines
    all_alerts = await pod_scraper.get_event_data(alert.pod_event_id)
    for alt_alert in all_alerts:
        matches = get_matching_lines(lines, alt_alert, logger, only_return_profitable, print_alert=False)
        output.extend([(match, alt_alert) for match in matches])
    #output.extend(get_matching_lines(lines, alert, logger, only_return_profitable))
    # Sort by EV
    output = sorted(
        output, key=lambda x: odds.compute_ev_profit(int(x[0].last_odds), int(x[1].no_vig_price)), reverse=True
    )
    return output


async def get_event_lines(
    session: Session,
    event: Event,
    commit: bool = False,
    all_lines: bool = True,
    **kwargs,
) -> List[Line]:
    """Get lines for an event.

    Args:
        session: DB session.
        event: Event to get lines for.
        commit: Commit to DB.
        all_lines: Get all lines - used for arbing.
    """
    if event.bovada_link is None:
        return []
    book = Book.get_by_name(session, bv.SITE_NAME)
    json_data = None
    try:
        json_data = get_event_data(event.bovada_link)
        event_data = json_data[0]["events"][0]
    except Exception as e:
        logger.error(f"Bad data:  {event} {e}")
        # event.bovada_link = None
        # session.commit()
        return []
    return parse_lines(
        session, event_data, event, book, commit=commit, verbose=False, all_lines=all_lines,
    )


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
            Event.bovada_link.isnot(None),
            Event.start_date > dt.datetime.utcnow(),
        ).all()
        for event in events:
            print(event)
            lines = asyncio.get_event_loop().run_until_complete(get_event_lines(session, event, commit=commit))
