"""Scrape data from Bovada's website."""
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

from tools import leagues, utils, global_config as conf, const
from tools.bet.utils import red
from tools.book.betnow import logger
from tools.book.betnow import core as bn
from tools.db import get_session, Book, Sport, Event, Line, Team, PodAlert, get_matching_lines
from tools.utils import MLB_ACCRONYM_MAP
from tools.utils.proxy import get_smart_proxy_dict

_USE_PROXY = conf.BetNow.USE_PROXY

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
    league_id: str


@cachetools.func.ttl_cache(maxsize=conf.CACHE_MAX_SIZE, ttl=60*60)
def fetch_leagues_from_menu() -> List[_League]:
    """Cached league list from menu."""
    all_leagues = []
    proxies = get_smart_proxy_dict() if _USE_PROXY else {}
    scraper = bn.get_scraper(auth=True)
    resp = scraper.get(bn.MENU_URL, proxies=proxies)
    if "An Error has ocurred!!!" in resp.text[:3000]:
        raise ValueError("Error fetching leagues from menu")

    soup = bs4.BeautifulSoup(resp.text, "html.parser")
    sport_names = [s.text.strip() for s in soup.find_all(class_="sportName")]
    sport_leagues = soup.find_all(class_="selecleagues")
    for sport_name, sport_soup in zip(sport_names, sport_leagues):
        if sport_name.lower() in ["esports", "auto racing", "futures", "politics"]:
            continue
        league_list = [x.strip() for x in sport_soup.text.split("\n") if x.strip()]
        league_ids = [x["value"] for x in sport_soup.find_all(class_="leagueCheck")]
        for lg, lg_id in zip(league_list, league_ids):
            if bn.is_bad_league(lg):
                continue
            all_leagues.append(
                _League(sport=leagues.Sport.get_sport(sport_name.upper()), league=lg, league_id=lg_id)
            )
    return all_leagues


def _clean_mlb_team_name(team_name: str) -> str:
    # Remove pitcher name
     return utils.clean_name(team_name.split("(")[0].strip(), leagues.Sport.BASEBALL)


# @cachetools.func.ttl_cache(maxsize=conf.CACHE_MAX_SIZE, ttl=15*60)
def fetch_all_events_soup() -> bs4.BeautifulSoup:
    proxies = get_smart_proxy_dict() if _USE_PROXY else {}
    all_leagues = fetch_leagues_from_menu()
    scraper = bn.get_scraper(auth=True)

    url = bn.EVENTS_URL.format(
        rand1=str(int(time.time() * 1000))[-5:],
        rand2=str(int(time.time() * 1000 * 12347799))[-12:],
        league_list="&".join([l.league_id for l in all_leagues])
    )
    resp = scraper.get(url, proxies=proxies)
    if "An Error has ocurred!!!" in resp.text[:3000]:
        raise ValueError("Error fetching events from schedule text")
    return bs4.BeautifulSoup(resp.text, "html.parser")


def _clean_event_name(event: str, sport: leagues.Sport, league_name: str) -> str:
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


def scrape_lines(commit: bool = True, all_sports: bool = False):
    """Scrape lines from website."""
    soup = fetch_all_events_soup()
    league_names = [x.text.strip() for x in soup.find_all(class_="sbl_league")]
    league_soups = soup.find_all(class_="leagueswrapper")
    league_sport_map = {lg.league: lg.sport for lg in fetch_leagues_from_menu()}
    for league_name, league_soup in zip(league_names, league_soups):
        if bn.is_bad_league(league_name):
            continue
        _parse_data(league_sport_map[league_name], league_name, league_soup)


def _clean_league(league_name: str) -> str:
    # TODO
    return (
        league_name
        .replace(" 1st H", "")
        .replace(" 2nd H", "")
        .replace(" Qtrs", "")
        .replace(" Periods", "")
        .replace(" Open Matchups", "")
        .replace(" Men", "")
        .replace(" Women", "")
        .replace(" Basketball", "")
        .replace(" Alternative Run Line", "")
        .replace(" 5 Innings", "")
        .replace("NCAAB", "NCAA")
        .replace("- Extra Games", "")
    ).strip()


def _parse_data(
    sport: leagues.Sport,
    league: str,
    soup: bs4.BeautifulSoup,
):
    with get_session() as session:
        num_events = 0
        sport_id = Sport.get_or_create(session, name=sport.capitalize(), commit=True, verbose=True).id

        current_date = None
        teams = []
        eles = [x for x in soup.select('.leagueswrapper > table, .leagueswrapper > table + table')]
        for element in eles[:10]:
            # Check for a date and update the current_date variable
            if 'title' in element.get('class', []):
                date_cell = element.find('td', align='left')
                if date_cell:
                    current_date = date_cell.get_text(strip=True)

            # Process game information
            elif 'gamelinesborder' in element.get('class', []):
                # Extract the time for the game
                time_cell = element.find('span', class_='NoOnHold')
                if not time_cell:
                    continue
                game_time = time_cell.get_text(strip=True)
                game_datetime = dt.datetime.strptime(f"{current_date} {game_time}", '%a, %d %b %Y %I:%M %p')
                print(game_time)
                if dt.datetime.utcnow() + dt.timedelta(hours=conf.MAX_EVENT_START_OFFSET_HOURS) < game_datetime:
                    continue

                teams = []  # Reset the teams for each group
                # Iterate over game rows within the table
                for game_row in element.select('tr'):
                    team_cell = game_row.find('td', class_='gameInfoDisplay')
                    if team_cell:
                        team_info = team_cell.get_text(strip=True).split("\r\n")[1].strip()

                    # Parse spread line
                    spread_cell = game_row.find('td', align='left', width="80")
                    if spread_cell:
                        spread_info = parse_line_info(spread_cell, "Spread", team_info)
                        print(f"DateTime: {game_datetime}, Team: {team_info}, Line Info: {spread_info}")

                    # Parse total line
                    total_cell = game_row.find_all('td', width="80")[1]  # The second cell with width="80"
                    if total_cell:
                        total_info = parse_line_info(total_cell, "Total", team_info)  # team_info is used as a placeholder
                        print(f"DateTime: {game_datetime}, Team: {team_info}, Line Info: {total_info}")

                    # Parse money line
                    money_line_cell = game_row.find('td', align='left', style="", width="50")
                    if money_line_cell:
                        money_line_info = parse_line_info(money_line_cell, "MoneyLine", team_info)
                        print(f"DateTime: {game_datetime}, Team: {team_info}, Line Info: {money_line_info}")

                num_events += 1
                game = soup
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
                new_event.betnow_link = bn.BASE_URL + href
                session.commit()

    logger.debug(f"{sport.capitalize()} ({league}): Parsed {num_events} events")
    return


def extract_value_and_odds(text):
    # Splits the text into value and odds, converting them into the desired format
    parts = text.split()
    if len(parts) == 2:
        if "," in parts[0]:
            # Convert 2,2.5 to 2.25
            value = sum([float(x) for x in parts[0].split(",")]) / 2
        else:
            value = float(parts[0])
        odds = int(parts[1])
        return value, odds
    return None, None


def parse_line_info(cell, market, line_name):
    # Extracts and formats the line information
    text = cell.get_text(strip=True).replace('½', '.5').replace("EV", "+100").replace("PK", "0")
    if market == "Total":
        if text.startswith("O"):
            line_name = "Over"
        elif text.startswith("U"):
            line_name = "Under"
        text = text[3:].strip()  # Remove the initial O/U character
    if market == "MoneyLine":
        value = 0
        odds = int(text.strip())
    else:
        value, odds = extract_value_and_odds(text)
    return {"market": market, "value": value, "odds": odds, "line_name": line_name}


def find_event_lines(
    session: Session,
    event: Event,
    alert: PodAlert,
    only_return_profitable: bool = False,
    commit: bool = False,
) -> List[Line]:
    lines = get_event_lines(session, event, commit=commit)
    return get_matching_lines(lines, alert, logger, only_return_profitable)


def get_event_lines(
    session: Session,
    event: Event,
    commit: bool = False,
    ignore_time_filter: bool = False,
    all_lines: bool = False,
) -> List[Line]:
    """Get lines for an event."""
    if event.betnow_link is None:
        return []
    book = Book.get_by_name(session, bn.SITE_NAME)
    try:
        event_soup = get_event_data(event.betnow_link)
    except Exception as e:
        logger.error(f"Failed to get event data for {event.betnow_link}: {e}")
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
    resp = requests.get(web_url, headers=bn.HEADERS)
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

            if (
                sport in [leagues.Sport.SOCCER]
                and period == "Game"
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
            value = button.find(class_="bs").get("data-o-pts", "0")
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
            Event.betnow_link.isnot(None),
            Event.start_date > dt.datetime.utcnow(),
        ).all()
        for event in events:
            print(event)
            lines = get_event_lines(session, event, commit=commit, ignore_time_filter=True)

