"""Scrape data from BetOnline's website."""
import asyncio
import dataclasses as dc
import datetime as dt
import functools
import cachetools.func
import json
import os
import time
from typing import List, Optional, Dict

from sqlalchemy.orm import Session

from src import leagues, utils, const
from src import global_config as conf
from src.bet.utils import red
from src.book.betonline import logger
from src.book.betonline import core as bo
from src.book.sbetting import core as sb
from src.db import get_session, Book, Sport, Event, Line, Team, PodAlert, get_matching_lines
from src.pod import pod_scraper
from src.utils import odds
from src.bet.browsers import get_browser, shutdown

_USE_BROWSER_PROXY = conf.BetOnline.USE_PROXY

_SPORTS_TO_SCRAPE = [
    # POD sports
    leagues.Sport.TENNIS,
    leagues.Sport.MMA,
    leagues.Sport.VOLLEYBALL,
    leagues.Sport.HOCKEY,
    leagues.Sport.BASEBALL,
    leagues.Sport.BASKETBALL,
    leagues.Sport.SOCCER,
    leagues.Sport.HANDBALL,
    leagues.Sport.FOOTBALL,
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
        if self.sport == leagues.Sport.VOLLEYBALL and self.league == "International":
            return "International Friendlies"
        if self.schedule_text:
            return f"{self.league} - {self.schedule_text}"
        return self.league


def _fetch_league_api(league: _MenuLeague):
    time.sleep(0.1)
    scraper = bo.get_scraper(add_time=True)
    try:
        return scraper.post(
            league.post_url,
            json=league.payload,
            proxies=conf.BetOnline.PROXY.get_dict(conf.BetOnline.USE_PROXY),
            timeout=2,
        )
    except Exception as e:
        logger.error(f"Failed to fetch league data for {league.league}: {e}")
        return None


async def scrape_lines(commit: bool = True, all_sports: bool = False):
    """Scrape lines from BetOnline's website."""
    sports_to_scrape = _SPORTS_TO_SCRAPE
    if all_sports:
        sports_to_scrape += leagues.ADDITIONAL_SPORTS
    for sport in sports_to_scrape:
        scrape_sport(sport)
    shutdown()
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

    driver = get_browser(proxy=conf.BetOnline.PROXY.get_dict(conf.BetOnline.USE_PROXY))
    if 'betonline' not in driver.current_url:
        driver.get("https://sports.betonline.eu/sportsbook")

    for league in league_list:
        try:
            fetch_league_data(driver, league)
        except Exception as e:
            logger.error(f"Failed to fetch league data for {league.league}: {e}")
    return data


def fetch_league_data(driver, league: _MenuLeague):
    try:
        resp = _fetch_league_api(league)
        if resp is not None and resp.ok:
            parsed_data = _parse_json_data(league, resp.json())
        else:
            logger.error(f"Broke on {league.league}")
            data_dict = _fetch_league_data(driver, league)
            parsed_data = _parse_json_data(league, data_dict)
    except:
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
            if dt.datetime.utcnow() + dt.timedelta(hours=conf.MAX_EVENT_START_OFFSET_HOURS) < start_time:
                continue
            link = _get_link(
                json_data["GameOffering"]["Sport"], json_data["GameOffering"]["League"], game["Game"]["GameId"],
            )
            sb_link = _get_sb_link(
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
            league_fixed = utils.clean_league_name(league.league)
            if league_fixed == "Grand Salami":
                if league.sport == leagues.Sport.HOCKEY:
                    league_fixed = "NHL"
                elif league.sport == leagues.Sport.BASEBALL:
                    league_fixed = "MLB"
                else:
                    logger.info(red(f"Unknown Grand Salami sport: {league.sport}"))
            new_event.league = league_fixed
            new_event.betonline_link = link
            new_event.sbetting_link = sb_link
            session.commit()
            output.append(new_event)
    logger.debug(f"{league.sport.capitalize()} - {league.league}: Parsed {len(output)} events")
    return output


def _get_event(game, sport):
    if sport == leagues.Sport.BASEBALL:
        return f"{utils.clean_name(game['HomeTeam'], sport)} vs {utils.clean_name(game['AwayTeam'], sport)}"
    return f"{utils.clean_name(game['AwayTeam'], sport)} vs {utils.clean_name(game['HomeTeam'], sport)}"


def _get_link(sport: str, league: str, game_id: int):
    return bo.WEBSITE_URL.format(
        sport=sport.lower().replace(" ", "-"),
        league=league.lower().replace(" ", "%20"),
        game_id=game_id,
    )


def _get_sb_link(sport: str, league: str, game_id: int):
    return sb.WEBSITE_URL.format(
        sport=sport.lower().replace(" ", "-"),
        league=league.lower().replace(" ", "%20"),
        game_id=game_id,
    )


def get_leagues_from_menu(sport: leagues.Sport) -> List[_MenuLeague]:
    all_menus = get_menu()
    sport_name = "Martial Arts" if sport in [leagues.Sport.MMA, leagues.Sport.BOXING] else sport.capitalize()
    sport_data = [x for x in all_menus if x["Name"].lower() == sport_name.lower()]
    if sport_data:
        sport_data = sport_data[0]
    else:
        logger.warning(f"Sport {sport} not found in menu")
        return []
    return _parse_menu_leagues(sport_data, sport)


@functools.lru_cache
def get_menu() -> List[dict]:
    scraper = bo.get_scraper()
    resp = scraper.post(
        bo.MENU_URL,
        json=0,
        proxies=conf.BetOnline.PROXY.get_dict(conf.BetOnline.USE_PROXY),
    )

    if not resp.ok:
        raise ValueError(f"Failed to get menu: {resp.reason}")
    else:
        data = resp.json()
    all_menus = []
    for menu_items in data["MenuItems"]:
        all_menus.extend(menu_items["SubMenuItems"])
    return all_menus


def _parse_menu_leagues(data: dict, sport: leagues.Sport) -> List[_MenuLeague]:
    output = []
    for row in data["SubMenuItems"]:
        # First depth
        if not row["SubMenuItems"] and row.get("HasGames", False):
            # Stand alone league
            url_split = row["URL"].split("/")
            if len(url_split) == 3:
                # League
                if not bo.is_bad_league(row["Name"]):
                    output.append(
                        _MenuLeague(
                            sport=sport,
                            league=row["Name"].strip(),
                            sport_str=url_split[1],
                            league_str=url_split[2],
                            url=bo.BASE_URL + row["URL"],
                            is_contest=row.get("IsContest", False),
                            has_games=row.get("HasGames", False),
                            num_events=row.get("NumEvents", 0),
                        )
                    )
        else:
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
    scraper = bo.get_scraper()
    jsrequest = bo.build_js_request(league.post_url, scraper.headers, league.payload)
    result = driver.execute_script(jsrequest)
    if result == "":
        logger.error(f"Empty response for league {league.league}")
        return {}
    return json.loads(result)


async def find_event_lines(
    session: Session,
    event: Event,
    alert: PodAlert,
    commit: bool = False,
    only_return_profitable: bool = False,
):
    if not conf.BetOnline.IS_ACTIVE:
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
    """Get lines for an event."""
    if event.betonline_link is None:
        return []
    book = Book.get_by_name(session, bo.SITE_NAME)
    json_data = None
    try:
        json_data = get_event_data(event.betonline_link)
        event_data = json_data["EventOffering"]["PeriodEvents"]
    except:
        logger.error(f"Bad data for event: {event}, EventOffering={json_data.get('EventOffering')}")
        return []
    lines = parse_event_lines(
        session, event_data, event, book, commit=commit, verbose=False,
    )
    if all_lines:
        contests = json_data["EventOffering"].get("ContestTypes")
        if contests:
            prop_data = contests[-1].get("DescriptionGroup", [])
            game_id = json_data["EventOffering"].get("Event", {}).get("GameId")
            lines.extend(parse_prop_lines(
                session, prop_data, event, book, game_id, commit=commit, verbose=False,
            ))
        if event.league == "NHL" and "Home" in event.name and "Away" in event.name:
            last_line_market = lines[-1].market if lines else None
            lines.extend(
                _get_grand_salami_extra_lines(session, event, book, last_market=last_line_market, commit=commit)
            )
        if event.league == "MLB":
            if "Home" in event.name and "Away" in event.name:
                last_line_market = lines[-1].market if lines else None
                lines.extend(
                    _get_grand_salami_extra_lines(session, event, book, last_market=last_line_market, commit=commit)
                )
            else:
                # MLB has extra prop lines
                lines.extend(_get_mlb_extra_lines(session, event, book, commit=commit))
        return lines


def _get_grand_salami_extra_lines(
    session: Session,
    event: Event,
    book: Book,
    last_market: str = None,
    commit: bool = False,
    **kwargs,
) -> List[Line]:
    output = []
    # We want to subtract 1 from the game id to get the moneyline lines
    base_url, game_id = event.betonline_link.rsplit("/", 1)
    if last_market == const.Market.MONEYLINE:
        # Add 1 to game id for MoneyLines
        url = f"{base_url}/{int(game_id) + 1}"
    else:
        url = f"{base_url}/{int(game_id) - 1}"
    json_data = None
    try:
        json_data = get_event_data(url)
        event_data = json_data["EventOffering"]["PeriodEvents"]
        lines = parse_event_lines(
            session, event_data, event, book, commit=commit, verbose=False,
        )
        output.extend(lines)
    except:
        event_offering = json_data.get('EventOffering') if json_data else None
        logger.error(f"Bad Grand Salami data for event: {url}, EventOffering={event_offering}")
    return output


def _get_mlb_extra_lines(
    session: Session,
    event: Event,
    book: Book,
    commit: bool = False,
    **kwargs,
) -> List[Line]:
    output = []
    mlb_event_map = get_mlb_event_map()
    for url_replace, alt_line_name in zip(
        bo.ALT_BASEBALL_LINKS, ["adj-run-line", "alt-run-line", "r+h+e"]
    ):
        base_game_id = int(event.betonline_link.split("/")[-1])
        try:
            alt_game_id = mlb_event_map[base_game_id][alt_line_name]
            if alt_game_id is None:
                # logger.info(f"Missing {alt_line_name} for {event.name} - {base_game_id}")
                continue
        except:
            logger.error(f"Bad MLB data for event: {event.name} - {base_game_id} - {alt_line_name}")
            continue
        url = "https://sports.betonline.ag/sportsbook/baseball/{}/game/{}".format(
            url_replace, alt_game_id
        )
        json_data = None
        try:
            json_data = get_event_data(url)
            event_data = json_data["EventOffering"]["PeriodEvents"]
        except:
            event_offering = json_data.get('EventOffering') if json_data else None
            logger.error(f"Bad MLB data for event: {url}, EventOffering={event_offering}")
            continue
        lines = parse_event_lines(
            session, event_data, event, book, commit=commit, verbose=False, is_mlb_rhe=alt_line_name=="r+h+e",
        )
        output.extend(lines)
    return output


@cachetools.func.ttl_cache(maxsize=conf.CACHE_MAX_SIZE, ttl=conf.CACHE_TTL)
def get_mlb_event_map():
    # Get map of game id to the alt line game ids
    output = {}
    name_map = {}
    mlb_league = _MenuLeague(
        sport=leagues.Sport.BASEBALL,
        league="mlb",
        sport_str="baseball",
        league_str="mlb",
        url="https://sports.betonline.ag/sportsbook/baseball/mlb",
    )
    resp = _fetch_league_api(mlb_league)
    json_data = resp.json()
    for game in json_data["GameOffering"]["GamesDescription"]:
        name_map[game["Game"]["HomeTeam"]] = game["Game"]["GameId"]
        output[game["Game"]["GameId"]] = {
            "adj-run-line": None,
            "alt-run-line": None,
            "r+h+e": None,
        }
    for league_name in ["adj-run-line", "alt-run-line", "r+h+e"]:
        _league = _MenuLeague(
            sport=leagues.Sport.BASEBALL,
            league=league_name,
            sport_str="baseball",
            league_str=league_name,
            url=f"https://sports.betonline.ag/sportsbook/baseball/{league_name}",
        )
        resp = _fetch_league_api(_league)
        json_data = resp.json()
        for game in json_data["GameOffering"]["GamesDescription"]:
            base_game_id = name_map.get(game["Game"]["HomeTeam"])
            game_id = game["Game"]["GameId"]
            if not base_game_id:
                logger.error(f"Missing game id for {game['Game']['HomeTeam']}")
            else:
                output[base_game_id][league_name] = game_id

    return output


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


@cachetools.func.ttl_cache(maxsize=conf.CACHE_MAX_SIZE, ttl=conf.CACHE_TTL)
def get_event_data(link: str) -> dict:
    """Build payload from url."""
    payload = _get_event_payload_from_url(link)
    scraper = bo.get_scraper(add_time=True)
    resp = scraper.post(
        bo.EVENT_URL,
        proxies=conf.BetOnline.PROXY.get_dict(conf.BetOnline.USE_PROXY),
        json=payload,
    )
    if resp.status_code != 200:
        raise ValueError(
            f"Failed - {resp.status_code} - ({resp.reason}) to get event lines for {link}, payload={payload}"
        )
    return resp.json()


def parse_event_lines(
    session: Session,
    event_data: list,
    match_event: Event,
    book: Book,
    commit: bool = False,
    is_mlb_rhe: bool = False,
    verbose: bool = False,
) -> List[Line]:
    """Parse lines for event."""
    output = []
    sport = leagues.Sport(match_event.sport.name.upper())
    for period_data in event_data:
        period = utils.clean_period_name(period_data["Name"])
        # For non-NHL hockey, all "Game" periods are actually "Reg"
        # https://help.betonline.ag/articles/hockey-rules/
        if sport == leagues.Sport.HOCKEY and period == "Game" and match_event.league != "NHL":
            period = "Reg"
        # All soccer is also "Reg" only
        # https://help.betonline.ag/articles/soccer-rules/
        if sport == leagues.Sport.SOCCER and period == "Game":
            period = "Reg"
        period_data = period_data["Event"]
        game_id = period_data["GameId"]

        # output is market, line_name, points, odds, line_id
        line_data = _parse_market_line_odds(period_data)
        for row in line_data:
            if row[3] in ["0", 0, None]:
                # This means it isn't a valid bet
                continue
            market_name = utils.clean_market(row[0], sport, verbose=2)
            # Check if this is a "Sets" market
            if period_data["AwayTeam"][-5:] == " Sets" and period_data["HomeTeam"][-5:] == " Sets":
                # This is a "Sets" market
                if market_name == const.Market.TOTAL:
                    market_name = const.Market.SET_TOTAL
                elif market_name == const.Market.SPREAD:
                    market_name = const.Market.SET_SPREAD
                else:
                    logger.error(red(f"Unknown market for Sets: {market_name}"))
            if market_name == const.Market.DOUBLE_CHANCE:
                # DoubleChance has 2 moneyline outcomes split by "or"
                names = row[1].strip().split(" or ")
                line_name = (
                    f"{utils.clean_name(names[0].strip(), sport)} or {utils.clean_name(names[1].strip(), sport)}"
                )
            else:
                line_name = utils.clean_name(row[1], sport)
            if is_mlb_rhe:
                market_name = const.Market.TOTAL_HRE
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
                    price_id=0,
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
                    price_id=0,
                )
            new_line.last_odds = row[3]
            new_line.value = row[2] or 0.0
            if commit:
                session.commit()
            else:
                new_line.book = book
                new_line.event = match_event
                if conf.PRINT_ALL_LINES:
                    logger.debug(f"  - {new_line}")
            output.append(new_line)

    return output


def parse_prop_lines(
    session: Session,
    prop_data: list,
    match_event: Event,
    book: Book,
    game_id: int,
    commit: bool = False,
    verbose: bool = False,
) -> List[Line]:
    """Parse Prop Lines."""
    output = []
    sport = leagues.Sport(match_event.sport.name.upper())
    for period_data in prop_data:
        # Assume all props only have 1 contest??
        period = utils.clean_period_name(period_data["Description"], verbose=False)
        market_name = utils.clean_market(period_data["Description"], sport, verbose=2)
        if not market_name:
            # logger.info(f"Skipping market: {period_data['Description']}")
            continue
        period_data = period_data.get("Contests", [{}])[0]
        if len(period_data.get("Contestants", [])) != 2 and "Alternate Team Total " not in period_data["Description"]:
            continue

        market_id = period_data["ID"]
        for row in period_data.get("Contestants"):
            line_odds = row.get("Line", {}).get("MoneyLine", {}).get("Line")
            if line_odds in ["0", 0, None]:
                continue
            line_name = utils.clean_name(row["Name"], sport)
            # TODO - Big assumption???

            has_draw_line = (
                len(period_data.get("Contestants", [])) > 2
                and "Alternate Team Total " not in period_data["Description"]
            )
            outcome_id = f"{market_id}-{row['ID']}"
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
                    outcome_id=outcome_id,
                    game_id=game_id,
                    price_id=2,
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
                    outcome_id=outcome_id,
                    game_id=game_id,
                    price_id=2,
                )
            new_line.last_odds = line_odds
            if "Over/Under" in period_data["Description"] and "Goals" in period_data["Description"]:
                # Parse out line - "Over/Under 1.5 Goals"
                new_line.value = float(period_data["Description"].split(" ")[1])
            elif "Over / Under" in period_data["Description"] and "Goals" in period_data["Description"]:
                # Parse out line - "Over / Under 1.5 Goals"
                new_line.value = float(period_data["Description"].replace("Goals - ", "").split()[3])
            else:
                new_line.value = row.get("ThresholdLine", 0.0)
            if commit:
                session.commit()
            else:
                new_line.book = book
                new_line.event = match_event
            output.append(new_line)
            if conf.PRINT_ALL_LINES:
                logger.debug(f"  - {new_line}")

    return output



def _parse_market_line_odds(game_data: dict) -> List[tuple]:
    output = [
        (
            const.Market.MONEYLINE,
            game_data["AwayTeam"],
            0.0,
            game_data["AwayLine"]["MoneyLine"]["Line"],
            game_data["AwayRotation"],
            game_data.get("DrawRotation", game_data.get("DrawRotaion")) not in [None, 0],
        ),
        (
            const.Market.MONEYLINE,
            game_data["HomeTeam"],
            0.0,
            game_data["HomeLine"]["MoneyLine"]["Line"],
            game_data["HomeRotation"],
            game_data.get("DrawRotation", game_data.get("DrawRotaion")) not in [None, 0],
        ),
        (
            const.Market.MONEYLINE,
            "Draw",
            0.0,
            game_data["DrawLine"]["MoneyLine"]["Line"],
            game_data.get("DrawRotation", game_data.get("DrawRotaion", -1)),
            game_data.get("DrawRotation", game_data.get("DrawRotaion")) not in [None, 0],
        ),
        (
            const.Market.SPREAD,
            game_data["AwayTeam"],
            float(game_data["AwayLine"]["SpreadLine"]["Point"]),
            game_data["AwayLine"]["SpreadLine"]["Line"],
            game_data["AwayRotation"],
            False,
        ),
        (
            const.Market.SPREAD,
            game_data["HomeTeam"],
            float(game_data["HomeLine"]["SpreadLine"]["Point"]),
            game_data["HomeLine"]["SpreadLine"]["Line"],
            game_data["HomeRotation"],
            False,
        ),
        (
            const.Market.TOTAL,
            "Over",
            float(game_data["TotalLine"]["TotalLine"]["Point"]),
            game_data["TotalLine"]["TotalLine"]["Over"]["Line"],
            game_data["AwayRotation"],
            False,
        ),
        (
            const.Market.TOTAL,
            "Under",
            float(game_data["TotalLine"]["TotalLine"]["Point"]),
            game_data["TotalLine"]["TotalLine"]["Under"]["Line"],
            game_data["HomeRotation"],
            False,
        ),
        # Team Totals
        (
            "Total Points - " + game_data["AwayTeam"],
            "Over",
            float(game_data["AwayLine"]["TeamTotalLine"]["Point"]),
            game_data["AwayLine"]["TeamTotalLine"]["Over"]["Line"],
            game_data["AwayRotation"],
            False,
        ),
        (
            "Total Points - " + game_data["HomeTeam"],
            "Under",
            float(game_data["HomeLine"]["TeamTotalLine"]["Point"]),
            game_data["HomeLine"]["TeamTotalLine"]["Under"]["Line"],
            game_data["HomeRotation"],
            False,
        ),
    ]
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
            Event.betonline_link.isnot(None),
            Event.start_date > dt.datetime.utcnow(),
        ).all()
        for event in events:
            print(event)
            lines = asyncio.get_event_loop().run_until_complete(get_event_lines(session, event, commit=commit))
