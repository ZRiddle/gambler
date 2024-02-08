"""Scrape data from Bovada's website."""
import datetime as dt
from typing import List

import grequests
import requests
from sqlalchemy.orm import Session

from src import leagues, utils, odds
from src.bet.utils import green
from src.bovada import logger, get_event_data
from src.bovada import core as bv
from src.db import get_session, Book, Sport, Event, Line, Team, PodAlert
from src.proxy import get_smart_proxy_dict

_USE_PROXY = True
_SCRAPE_LINES = False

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
    # leagues.Sport.BASEBALL,

    # leagues.Sport.BOXING,
    # leagues.Sport.CRICKET,
    # leagues.Sport.RUGBY_UNION,
    # leagues.Sport.TABLE_TENNIS,
]


def _info(msg: str):
    logger.info(f"{green('[Bovada]')} {msg}")


def _debug(msg: str):
    logger.debug(f"{green('[Bovada]')} {msg}")


def _error(msg: str):
    logger.error(f"[Bovada] {msg}")


def _get_url(sport: leagues.Sport):
    url_params = bv.URL_PARAMS[sport]
    return bv.BASE_URL.format("/".join(url_params))


# Doesn't work for Bovada
# def _async_fetch_data(sport_list: List[leagues.Sport]) -> List[requests.Response]:
#     MAX_CONNECTIONS = 2
#     temp_list = [_get_url(sport) for sport in sport_list]
#     print(temp_list)
#     results = []
#     while temp_list:
#         time.sleep(0.3)
#         sublist = temp_list[:MAX_CONNECTIONS]
#         del temp_list[:MAX_CONNECTIONS]
#         if _USE_PROXY:
#             rs = (grequests.get(u, headers=bv.HEADERS, timeout=1, proxies=get_smart_proxy_dict()) for u in sublist)
#         else:
#             rs = (grequests.get(u, headers=bv.HEADERS, timeout=1) for u in sublist)
#         results.extend(grequests.map(rs))
#     return results

def _fetch_data(sport_list: List[leagues.Sport]) -> List[requests.Response]:
    """Fetch data for a list of sports."""
    output = []
    for sport in sport_list:
        url = _get_url(sport)
        if _USE_PROXY:
            resp = requests.get(url, headers=bv.HEADERS, proxies=get_smart_proxy_dict(), verify=False)
        else:
            resp = requests.get(url, headers=bv.HEADERS, verify=False)
        output.append(resp)
    return output


def scrape_lines(commit: bool = True) -> List[Line]:
    """Scrape lines from Bovada's website."""
    output = []
    _debug("Fetching data")
    resp_list = _fetch_data(_SPORTS_TO_SCRAPE)
    success_count = sum([(resp is not None and resp.ok) for resp in resp_list])
    _debug(f"Success: {success_count}/{len(resp_list)}")
    loop = [[sport, resp] for sport, resp in zip(_SPORTS_TO_SCRAPE, resp_list)]
    with get_session() as session:
        book = Book.get(session, name=bv.SITE_NAME)
        for sport, resp in loop:
            output.extend(scrape_sport(session, book, sport, resp))
    if commit:
        session.commit()
        _info("Committed all lines to the database")

    return output


def scrape_sport(
    session: Session,
    book: Book,
    sport: leagues.Sport,
    resp: requests.Response,
) -> List[Line]:
    """Scrape lines for a specific sport."""
    if resp is None or not resp.ok:
        _error(f"Failed to get data for {sport}")
        return []
    json_data = resp.json()
    return _parse_json_data(session, book, sport, json_data)


def _parse_league_name(group: dict, sport: leagues.Sport) -> str:
    if sport == leagues.Sport.BOXING:
        league_fixed = sport.capitalize()
    else:
        try:
            # Grab last league or tournament in the path
            league_fixed = [
                row["description"] for row in group["path"][::-1] if row["type"] in ["TOURNAMENT", "LEAGUE"]
            ][0]
        except:
            league_fixed = sport.capitalize()
    return league_fixed.replace("College Basketball", "NCAA").replace("College Football", "NCAAF")


def _parse_json_data(
    session: Session,
    book: Book,
    sport: leagues.Sport,
    json_data: dict,
) -> List[Line]:
    """Parse the events and lines and add to DB."""
    output = []
    sport_id = Sport.get_or_create(session, name=sport.capitalize(), commit=True, verbose=True).id
    _debug(f"Parsing {len(json_data)} leagues for sport {sport.capitalize()}")
    for group in json_data:
        league = _parse_league_name(group, sport)
        for event_data in group["events"]:
            event_name = utils.clean_event_name(event_data["description"].strip(), sport)
            team1_name, team2_name = event_name.split(" vs ")
            team1 = Team.get_or_create(session, commit=True, verbose=True, name=team1_name, sport_id=sport_id)
            team2 = Team.get_or_create(session, commit=True, verbose=True, name=team2_name, sport_id=sport_id)
            new_event = Event.get_or_create(
                session,
                verbose=True,
                commit=True,
                name=event_name,
                start_date=dt.datetime.fromtimestamp(event_data["startTime"] / 1000),
                sport_id=sport_id,
                league=league,
                team1_id=team1.id,
                team2_id=team2.id,
            )
            new_event.bovada_link = bv.WEBSITE_URL.format(event_data.get("link"))
            if _SCRAPE_LINES:
                output.extend(parse_lines(session, event_data, new_event, book.id))
    return output


def parse_lines(
    session: Session,
    event_data: dict,
    match_event: Event,
    book_id: int,
    verbose: bool = True,
) -> List[Line]:
    output = []
    for market_data in event_data["displayGroups"][0]["markets"]:
        has_draw_line = market_data["description"] == "3-Way Moneyline"
        market_name = utils.clean_market(market_data["description"])
        period = utils.clean_period_name(market_data.get("period", {}).get("description"))
        for line in market_data["outcomes"][:7]:
            line_name = utils.clean_name(line["description"].strip(), match_event.sport)
            handicap2 = line["price"].get("handicap2", "")
            if handicap2:
                handicap = str((float(line["price"].get("handicap", "")) + float(handicap2)) / 2)
            else:
                handicap = line["price"].get("handicap", "")
            odds_american = odds.guess_odds_type_to_american(line["price"]["american"])
            new_line = Line.get_or_create(
                session,
                verbose=verbose,
                book_id=book_id,
                event_id=match_event.id,
                period=period,
                market=market_name,
                name=line_name,
                has_draw_line=has_draw_line,
                outcome_id=line["id"],
            )
            new_line.last_odds = odds_american
            new_line.price_id = line["price"]["id"]
            if handicap and new_line.value != handicap:
                new_line.value = handicap
            output.append(new_line)
    return output


def find_event_lines(session: Session, event: Event, alert: PodAlert):
    book_id = session.query(Book).filter(Book.name == "Bovada").first().id
    json_data = get_event_data(event.bovada_link)
    # Parse lines
    event_data = json_data[0]["events"][0]
    lines = parse_lines(session, event_data, event, book_id, verbose=False)

    value_txt = ""
    if alert.points:
        value_txt = f" {alert.points}"

    print(
        f"Alert line: [{alert.market}{value_txt}]\t"
        f"{odds.guess_odds_type_to_american(alert.no_vig_price) }"
        f"| {alert.period} "
        f"| {alert.outcome} "
    )

    for line in lines:
        value_txt = ""
        if line.value:
            value_txt = f" {line.value}"
        if line.market == alert.market and line.value == alert.points:
            print(green(f"[{line.market}{value_txt}]\t{line.last_odds} | {alert.period} | {line.name}"))
        else:
            print(f"[{line.market}{value_txt}]\t{line.last_odds} | {alert.period} | {line.name}")
    return lines


if __name__ == "__main__":
    scrape_lines()
    _info("Done!")
