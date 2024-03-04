"""Scrape data from BetOnline's website."""
import dataclasses as dc
import datetime as dt
import functools
import json
import os
import time
from typing import List, Optional, Dict

import grequests
import requests
from sqlalchemy.orm import Session

from src import leagues, utils
from src import global_config as conf
from src.betonline import logger
from src.betonline import core as bo
from src.db import get_session, Book, Sport, Event, Line, Team, PodAlert, Bet, get_matching_lines
from src.proxy import get_smart_proxy_dict
from src.bet.browsers import get_browser, shutdown

_USE_PROXY = False
_USE_BROWSER_PROXY = False
_MENU_CACHE_PATH = "betonline.menu.cache.json"

_SPORTS_TO_SCRAPE = [
    # POD sports
    leagues.Sport.TENNIS,
    leagues.Sport.MMA,
    leagues.Sport.VOLLEYBALL,
    leagues.Sport.HOCKEY,
    leagues.Sport.BASKETBALL,
    leagues.Sport.SOCCER,
    leagues.Sport.HANDBALL,
    # leagues.Sport.FOOTBALL,
]


@dc.dataclass
class _MenuLeague:
    sport: leagues.Sport
    league: str
    sport_str: str
    league_str: str
    url: str
    schedule_text: Optional[str] = None
    is_contest: Optional[bool] = False
    has_games: Optional[bool] = False
    num_events: Optional[int] = 0

    @property
    def post_url(self) -> str:
        # if self.is_contest:
        #     return bo.CONTEST_URL
        if self.schedule_text:
            return bo.SCHEDULE_TEXT_URL
        else:
            return bo.LEAGUE_URL

    @property
    def payload(self) -> Dict[str, str]:
        if self.is_contest:
            return {
                "ContestType": self.league_str,
                "ContestType2": self.schedule_text,
                "filterTime": 0,
            }
        output = {
            "Sport": self.sport_str,
            "League": self.league_str,
            "filterTime": 0,
            "Period": -1,
            "ScheduleText": None,
        }
        if self.schedule_text:
            output["ScheduleText"] = self.schedule_text
        return output

    @property
    def league_name(self) -> str:
        if self.schedule_text:
            return f"{self.league} - {self.schedule_text}"
        return self.league


def _fetch_league_api(league: _MenuLeague):
    time.sleep(0.1)
    try:
        return requests.post(
            league.post_url,
            json=league.payload,
            headers=bo.HEADERS,
            proxies=get_smart_proxy_dict(),
            timeout=2,
        )
    except:
        logger.error(f"Failed to fetch league data for {league.league}")
        return None

def scrape_lines(commit: bool = True, all_sports: bool = False):
    """Scrape lines from BetOnline's website."""
    sports_to_scrape = _SPORTS_TO_SCRAPE
    if all_sports:
        sports_to_scrape += leagues.ADDITIONAL_SPORTS
    for sport in sports_to_scrape:
        scrape_sport(sport)
    return


def scrape_sport(
    sport: leagues.Sport,
) -> List[Line]:
    """Scrape lines for a specific sport."""
    league_list = get_leagues_from_menu(sport)
    league_list = [
        lg for lg in league_list if lg.num_events > 0 and lg.has_games
    ]
    data = []

    driver = get_browser(proxy=_USE_BROWSER_PROXY)
    if 'betonline' not in driver.current_url:
        driver.get("https://sports.betonline.eu/sportsbook")

    for league in league_list:
        try:
            fetch_league_data(driver, league)
        except Exception as e:
            logger.error(f"Failed to fetch league data for {league.league}: {e}")
    shutdown()
    return data


def fetch_league_data(driver, league: _MenuLeague):
    if not league.schedule_text:
        resp = _fetch_league_api(league)
        if resp is not None and resp.ok:
            parsed_data = _parse_json_data(league, resp.json())
        else:
            logger.error(f"Broke on {league.league}")
            data_dict = _fetch_league_data(driver, league)
            parsed_data = _parse_json_data(league, data_dict)
    else:
        try:
            data_dict = _fetch_league_data(driver, league)
            parsed_data = _parse_json_data(league, data_dict)
        except:
            logger.error(f"Broke on {league.league}")
            # data_dict = _fetch_league_data(driver, league)
            # parsed_data = _parse_json_data(league, data_dict)
            parsed_data = []
    return parsed_data


def _parse_json_data(
    league: _MenuLeague,
    json_data: dict,
) -> List[Event]:
    with get_session() as session:
        output = []
        if (
                json_data is None or
                json_data["GameOffering"] is None or
                json_data["GameOffering"]["GamesDescription"] is None
        ):
            return output
        sport_id = Sport.get_or_create(session, name=league.sport.capitalize(), commit=True, verbose=True).id
        for game in json_data["GameOffering"]["GamesDescription"]:
            start_time = dt.datetime.strptime(game["Game"]["WagerCutOff"], "%Y-%m-%dT%H:%M:%S")
            if dt.datetime.now() + dt.timedelta(hours=conf.MAX_EVENT_START_OFFSET_HOURS) < start_time:
                continue
            link = _get_link(
                json_data["GameOffering"]["Sport"], json_data["GameOffering"]["League"], game["Game"]["GameId"],
            )
            event_name = _get_event(game["Game"], league.sport)
            team1_name, team2_name = event_name.split(" vs ")
            team1 = Team.get_or_create(session, commit=True, verbose=True, name=team1_name, sport_id=sport_id)
            team2 = Team.get_or_create(session, commit=True, verbose=True, name=team2_name, sport_id=sport_id)
            new_event = Event.get_or_create(
                session,
                verbose=True,
                commit=True,
                start_date=start_time,
                sport_id=sport_id,
                team1_id=team1.id,
                team2_id=team2.id,
            )
            if not new_event.name:
                new_event.name = event_name
            if not new_event.league:
                new_event.league = league.league
            new_event.betonline_link = link
            session.commit()
            output.append(new_event)
    logger.debug(f"{league.sport.capitalize()} - {league.league}: Parsed {len(output)} events")
    return output


def _get_event(game, sport):
    return f"{utils.clean_name(game['HomeTeam'], sport)} vs {utils.clean_name(game['AwayTeam'], sport)}"


def _get_link(sport: str, league: str, game_id: int):
    return bo.WEBSITE_URL.format(
        sport=sport.lower().replace(" ", "-"),
        league=league.lower().replace(" ", "%20"),
        game_id=game_id,
    )


def get_leagues_from_menu(sport: leagues.Sport) -> List[_MenuLeague]:
    all_menus = get_menu()
    sport_name = "Martial Arts" if sport == leagues.Sport.MMA else sport.capitalize()
    sport_data = [x for x in all_menus if x["Name"].lower() == sport_name.lower()]
    if sport_data:
        sport_data = sport_data[0]
    else:
        logger.warning(f"Sport {sport} not found in menu")
        return []
    return _parse_menu_leagues(sport_data, sport)


@functools.lru_cache
def get_menu() -> List[dict]:
    if _USE_PROXY:
        resp = requests.post(
            bo.MENU_URL,
            json=0,
            headers=bo.HEADERS,
            proxies=get_smart_proxy_dict(),
            verify=False,
        )
    else:
        resp = requests.post(bo.MENU_URL, json=0, headers=bo.HEADERS, verify=False)

    if not resp.ok:
        logger.error(f"get_menu() - Response Not okay: {resp.reason} - {resp.text} - {resp.headers}")
        logger.info("Using cache...")
        if not os.path.exists(_MENU_CACHE_PATH):
            raise ValueError(f"Failed to get menu: {resp.reason}")
        with open(_MENU_CACHE_PATH, "r") as f:
            data = json.load(f)
    else:
        data = resp.json()
        with open(_MENU_CACHE_PATH, "w") as f:
            json.dump(data, f)
    all_menus = []
    for menu_items in data["MenuItems"]:
        all_menus.extend(menu_items["SubMenuItems"])
    return all_menus


def _parse_menu_leagues(data: dict, sport: leagues.Sport) -> List[_MenuLeague]:
    output = []
    for row in data["SubMenuItems"]:
        for league_row in row["SubMenuItems"]:
            url_split = league_row["URL"].split("/")
            if len(url_split) == 3:
                # League
                if not bo.is_bad_league(row["Name"] + league_row["Name"]):
                    output.append(
                        _MenuLeague(
                            sport=sport,
                            league=row["Name"].strip(),
                            sport_str=url_split[1],
                            league_str=url_split[2],
                            url=bo.BASE_URL+league_row["URL"],
                            is_contest=league_row.get("IsContest", False),
                            has_games=league_row.get("HasGames", False),
                            num_events=league_row.get("NumEvents", 0),
                        )
                    )
            elif len(url_split) == 4:
                # Schedule Text
                if not bo.is_bad_league(row["Name"] + league_row["Name"]):
                    output.append(
                        _MenuLeague(
                            sport=sport,
                            league=f'{league_row["Name"].strip()}',
                            sport_str=url_split[1],
                            league_str=url_split[2],
                            schedule_text=url_split[3],
                            url=bo.BASE_URL+league_row["URL"],
                            is_contest=league_row.get("IsContest", False),
                            has_games=league_row.get("HasGames", False),
                            num_events=league_row.get("NumEvents", 0),
                        )
                    )
            else:
                raise ValueError(
                    f"[BetOnline] error in url split. expected len 3 or 4, got {len(url_split)} - {league_row['URL']}"
                )
    return output


def _fetch_league_data(driver, league: _MenuLeague) -> dict:
    jsrequest = bo.build_js_request(league.post_url, bo.HEADERS, league.payload)
    result = driver.execute_script(jsrequest)
    if result == "":
        logger.error(f"Empty response for league {league.league}")
        return {}
    return json.loads(result)


def find_event_lines(
    session: Session,
    event: Event,
    alert: PodAlert,
    commit: bool = True,
    only_return_profitable: bool = False,
):
    lines = get_event_lines(session, event, commit=commit)
    return get_matching_lines(lines, alert, logger, only_return_profitable=only_return_profitable)


def get_event_lines(
    session: Session,
    event: Event,
    commit: bool = True,
    **kwargs,
) -> List[Line]:
    """Get lines for an event."""
    if event.betonline_link is None:
        return []
    book = Book.get_by_name(session, bo.SITE_NAME)
    json_data = get_event_data(event.betonline_link)
    try:
        event_data = json_data["EventOffering"]["PeriodEvents"]
    except:
        logger.error(f"Bad data for event: {event}, data={json_data}")
        return []
    return parse_event_lines(session, event_data, event, book, commit=commit, verbose=False)


def _get_event_payload_from_url(link: str) -> dict:
    """Build payload from url.

    Input: https://sports.betonline.eu/sportsbook/tennis/challenger/game/490317753
    output: {
        "sport": "tennis",
        "league": "challenger",
        "gameID": 490317753,
        "scheduleText": None,
    }
    """
    items = link.replace("%20", " ").split("sportsbook/")[-1].split("/")
    return {
        "sport": items[0],
        "league": items[1],
        "gameID": int(items[-1]),
        "scheduleText": None,
    }


def get_event_data(link: str) -> dict:
    """Build payload from url."""
    payload = _get_event_payload_from_url(link)
    resp = requests.post(
        bo.EVENT_URL,
        json=payload,
        headers=bo.HEADERS,
        # proxies=get_smart_proxy_dict(),
        verify=False,
    )
    if resp.status_code != 200:
        logger.error(f"Failed - {resp.status_code} - ({resp.reason}) to get event lines for {link}, payload={payload}")
        return {}
    return resp.json()


def parse_event_lines(
    session: Session,
    event_data: dict,
    match_event: Event,
    book: Book,
    commit: bool = True,
    verbose: bool = False,
) -> List[Line]:
    """Parse lines for event."""
    output = []
    sport = leagues.Sport(match_event.sport.name.upper())
    for period_data in event_data:
        period = utils.clean_period_name(period_data["Name"])
        period_data = period_data["Event"]
        game_id = period_data["GameId"]
        # output is market, line_name, points, odds, line_id
        line_data = _parse_market_line_odds(period_data)
        for row in line_data:
            if row[3] in ["0", 0, None]:
                # This means it isn't a valid bet
                continue
            market_name = utils.clean_market(row[0])
            line_name = utils.clean_name(row[1], sport)
            if commit:
                new_line = Line.get_or_create(
                    session,
                    verbose=verbose,
                    book_id=book.id,
                    event_id=match_event.id,
                    period=period,
                    market=market_name,
                    name=line_name,
                    has_draw_line=row[5],
                    outcome_id=row[4],
                    game_id=game_id,
                    commit=commit,
                )
            else:
                new_line = Line(
                    book_id=book.id,
                    event_id=match_event.id,
                    period=period,
                    market=market_name,
                    name=line_name,
                    has_draw_line=row[5],
                    outcome_id=row[4],
                    game_id=game_id,
                )
            new_line.last_odds = row[3]
            new_line.value = row[2] or "0"
            if commit:
                session.commit()
            else:
                new_line.book = book
                new_line.event = match_event
            output.append(new_line)

    return output


def _parse_market_line_odds(game_data: dict) -> List[tuple]:
    output = [
        (
            "MoneyLine",
            game_data["AwayTeam"],
            "0",
            game_data["AwayLine"]["MoneyLine"]["Line"],
            game_data["AwayRotation"],
            game_data.get("DrawRotation", game_data.get("DrawRotaion")) is not None,
        ),
        (
            "MoneyLine",
            game_data["HomeTeam"],
            "0",
            game_data["HomeLine"]["MoneyLine"]["Line"],
            game_data["HomeRotation"],
            game_data.get("DrawRotation", game_data.get("DrawRotaion")) is not None,
        ),
        (
            "MoneyLine",
            "Draw",
            "0",
            game_data["DrawLine"]["MoneyLine"]["Line"],
            game_data.get("DrawRotation", game_data.get("DrawRotaion", -1)),
            game_data.get("DrawRotation", game_data.get("DrawRotaion")) is not None,
        ),
        (
            "Point Spread",
            game_data["AwayTeam"],
            game_data["AwayLine"]["SpreadLine"]["Point"],
            game_data["AwayLine"]["SpreadLine"]["Line"],
            game_data["AwayRotation"],
            False,
        ),
        (
            "Point Spread",
            game_data["HomeTeam"],
            game_data["HomeLine"]["SpreadLine"]["Point"],
            game_data["HomeLine"]["SpreadLine"]["Line"],
            game_data["HomeRotation"],
            False,
        ),
        (
            "Total",
            "Over",
            game_data["TotalLine"]["TotalLine"]["Point"],
            game_data["TotalLine"]["TotalLine"]["Over"]["Line"],
            game_data["AwayRotation"],
            False,
        ),
        (
            "Total",
            "Under",
            game_data["TotalLine"]["TotalLine"]["Point"],
            game_data["TotalLine"]["TotalLine"]["Under"]["Line"],
            game_data["HomeRotation"],
            False,
        ),
    ]
    return output


if __name__ == "__main__":
    scrape_lines()
    logger.info("Done!")
