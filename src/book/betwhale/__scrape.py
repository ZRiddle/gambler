"""Scrape data from BetWhale's website."""
import datetime as dt
import cachetools.func
import re
import time
from typing import List, Dict, Set

from sqlalchemy.orm import Session

from src import leagues, utils, const
from src.pod import pod_scraper
from src.utils import odds
from src import global_config as conf
from src.bet.utils import red
from src.book.betwhale import logger
from src.book.betwhale import core as bw
from src.db import get_session, Book, Sport, Event, Line, Team, PodAlert, get_matching_lines

_BATCH_SIZE = 500


def _create_url(
    sport: leagues.Sport,
    category: str,
    tournament_name: str,
    tournament_id: int,
    home_team: str,
    away_team: str,
    event_id: int,
) -> str:
    """Create the URL to get events."""
    sport_name = sport.name.lower().replace(" ", "_")
    if sport_name == "hockey":
        sport_name = "ice-hockey"
    return bw.SINGLE_EVENT_URL.format(
        sport_name=sport_name,
        category=re.sub(r'\W+', '-', category.lower().replace(" ", "-")),
        tournament_name=re.sub(r'\W+', '-', tournament_name.lower().replace(" ", "-")),
        tournament_id=tournament_id,
        home_team=re.sub(r'\W+', '-', home_team.lower().replace(" ", "-")),
        away_team=re.sub(r'\W+', '-', away_team.lower().replace(" ", "-")),
        event_id=event_id,
    )


def _fetch_events() -> List[dict]:
    """Fetch all events."""
    scraper = bw.get_scraper()
    scraper.headers["Accept"] = "application/json, text/plain, */*"
    scraper.headers["Host"] = "frame.betwhale.ag"
    scraper.headers["Referer"] = "https://frame.betwhale.ag/sport"
    resp = scraper.get(
        bw.EVENTS_URL,
        proxies=conf.BetWhale.PROXY.get_dict(conf.BetWhale.USE_PROXY),
    )
    if resp.status_code != 200:
        logger.error(red(f"Failed to get events: {resp.status_code} - {resp.text[:50]}"))
        # raise error to avoid caching bad data
        raise ValueError(f"Failed to get events: {resp.status_code} - {resp.text[:50]}")
    return resp.json()


@cachetools.func.ttl_cache(maxsize=conf.CACHE_MAX_SIZE, ttl=5*60)
def parse_events() -> tuple[Dict[int, dict], Dict[int, int]]:
    """Returns a list of event dicts and a set of tournament ids.

    events is a list of:
    {
        "Type": 1,
        "Name": "Spisska Nova Ves - HC 05 Banska Bystrica",
        "HomeTeamName": "Spisska Nova Ves",
        "AwayTeamName": "HC 05 Banska Bystrica",
        "BettingSourceType": 1,
        "BettingAvailability": 1,
        "IsLive": false,
        "DateOfMatch": "2024-03-18T17:00:00",
        "MarketsCount": 5,
        "OutcomesCount": 10,
        "Category": {
            "ID": 9392,
            "Name": "NHL",
        },
        "Tournament": {
            "ID": 39670,
            "Name": "Extraliga",
        },
        "SportType": {
            "ID": 1170,
            "Name": "Ice Hockey",
            "OriginalName": "Ice Hockey",
        },
        "ID": 3359744,
    },
    """
    # This can break and needs to be handled outside of this fcn
    event_list = _fetch_events()

    output = {}
    tournament_id_lookup = {}
    for event in event_list:
        # Ignore events without any markets
        if event["MarketsCount"] == 0:
            continue
        tournament_id = event["Tournament"]["ID"]
        tournament_id_lookup[event["ID"]] = tournament_id
        sport = leagues.Sport.get_sport(event["SportType"]["Name"])
        url = _create_url(
            sport=sport,
            category=event["Category"]["Name"],
            tournament_name=event["Tournament"]["Name"],
            tournament_id=tournament_id,
            home_team=event["HomeTeamName"],
            away_team=event["AwayTeamName"],
            event_id=event["ID"],
        )
        league_prefix = event.get("Category", {}).get("Name", "")
        # print(f"{league_prefix} - {event['Tournament']['Name']}")
        if league_prefix in ["USA", "NBA", "UFC", "Canada", "NHL", "NFL", "MLB"]:
            league_prefix = ""
        if league_prefix:
            league_prefix += " "

        output[event["ID"]] = {
            "id": event["ID"],
            # "category_id": event["Category"]["ID"],
            # "category_name": event["Category"]["Name"],
            # "tournament_id": tournament_id,
            # "tournament_name": event["Tournament"]["Name"],
            "date": dt.datetime.strptime(event["DateOfMatch"], "%Y-%m-%dT%H:%M:%S"),
            "sport": sport,
            "league": utils.clean_league_name(league_prefix + event["Tournament"]["Name"]),
            "home_team": utils.clean_name(event["HomeTeamName"], sport),
            "away_team": utils.clean_name(event["AwayTeamName"], sport),
            "home_team_raw": event["HomeTeamName"],
            "away_team_raw": event["AwayTeamName"],
            "url": url,
        }
    return output, tournament_id_lookup


def scrape_games(**kwargs) -> List[Event]:
    """Scrape games from BetWhale's website."""
    with get_session() as session:
        try:
            events, _ = parse_events()
            return _parse_events(session, events)
        except Exception as e:
            logger.error(f"Failed to scrape events: {e}")
            return []


def _parse_events(
    session: Session,
    json_data: Dict[int, dict],
) -> List[Event]:
    """Parse the events and lines and add to DB."""
    output = []
    # Create dict with {sport: [event1, event2, ...]}
    events_by_sport = {}
    for idx, row in json_data.items():
        sport = row["sport"]
        if sport not in events_by_sport:
            events_by_sport[sport] = []
        events_by_sport[sport].append(row)

    for sport, event_list in events_by_sport.items():
        if sport == leagues.Sport.ESPORTS:
            continue
        num_events = 0
        sport_id = Sport.get_or_create(session, name=sport.capitalize(), commit=True, verbose=True).id
        for row in event_list:
            if "series prices" in row["league"].lower():
                # print(f"Skipping {row['league']}")
                continue
            game_datetime = row["date"]
            if dt.datetime.utcnow() + dt.timedelta(hours=conf.MAX_EVENT_START_OFFSET_HOURS) < game_datetime:
                continue
            num_events += 1
            team1 = Team.get_or_create(session, commit=True, verbose=True, name=row["home_team"], sport_id=sport_id)
            team2 = Team.get_or_create(session, commit=True, verbose=True, name=row["away_team"], sport_id=sport_id)
            new_event = Event.get_or_create(
                session,
                verbose=True,
                commit=True,
                start_date=game_datetime,
                sport_id=sport_id,
                team1_id=team1.id,
                team2_id=team2.id,
                global_id=row["id"],
            )
            if not new_event.name:
                if sport in [
                    leagues.Sport.SOCCER, leagues.Sport.VOLLEYBALL,
                ]:
                    new_event.name = f"{team1.name} vs {team2.name}"
                else:
                    new_event.name = f"{team2.name} vs {team1.name}"
            if not new_event.league:
                new_event.league = row["league"]
            new_event.betwhale_link = row["url"]
            session.commit()
            output.append(new_event)
            if conf.PRINT_ALL_EVENTS:
                logger.debug(f"  - {new_event}")
        logger.debug(f"{sport.capitalize()}: Parsed {num_events} events")
    return output


# Find Lines Below ------------------------------
# -----------------------------------------------
def find_event_lines(
    session: Session,
    event: Event,
    alert: PodAlert,
    only_return_profitable: bool = False,
    commit: bool = False,
) -> List[Line]:
    if not conf.BetWhale.IS_ACTIVE:
        return []
    output = []
    lines = get_event_lines(session, event, commit=commit)
    # if check all lines
    all_alerts = pod_scraper.get_event_data(alert.pod_event_id)
    for alt_alert in all_alerts:
        matches = get_matching_lines(lines, alt_alert, logger, only_return_profitable, print_alert=False)
        output.extend([(match, alt_alert) for match in matches])
    #output.extend(get_matching_lines(lines, alert, logger, only_return_profitable))
    # Sort by EV
    if output:
        # print([odds.compute_ev_profit(int(x[0].last_odds), int(x[1].no_vig_price)) for x in output])
        output = sorted(
            output, key=lambda x: odds.compute_ev_profit(int(x[0].last_odds), int(x[1].no_vig_price)), reverse=True
        )
        # print([odds.compute_ev_profit(int(x[0].last_odds), int(x[1].no_vig_price)) for x in output])
    return output


def get_event_lines(
    session: Session,
    event: Event,
    commit: bool = False,
    **kwargs,
) -> List[Line]:
    """Get lines for an event.

    We get lines by tournament id AND by game id.
    So we need to cache the tournament id responses.

    Args:
        session: DB session.
        event: Event to get lines for.
        commit: Commit to DB.
    """
    if event.betwhale_link is None:
        return []
    try:
        # This will be cached, so fine to call a bunch
        events, tournament_id_lookup = parse_events()
        event_metadata = events[event.global_id]
    except KeyError as e:
        logger.error(f"Failed to find event id in events: {e} - likely too close to game time.")
        return []
    except Exception as e:
        logger.error(red(f"Failed to get events: {e}"))
        return []
    tournament_id = tournament_id_lookup.get(event.global_id)
    if not tournament_id:
        logger.error(red(f"Failed to find tournament id for event: {event}, {event.global_id}"))
        return []
    try:
        tournament_data = get_data_by_tournament_id(tournament_id)
    except Exception as e:
        logger.error(red(f"Failed to get event: {tournament_id} - {e}"))
        return []

    if event.global_id not in tournament_data:
        logger.error(red(f"Failed to find event in tournament data: {event.global_id}, {tournament_data.keys()}"))
        return []

    book = Book.get_by_name(session, bw.SITE_NAME)
    event_data = tournament_data[event.global_id]
    basic_lines = parse_lines(
        session, event_metadata, event_data, event, book, commit=commit, verbose=False,
    )
    # Try to get additional game lines
    try:
        game_data = get_data_by_game(event.global_id)
        return basic_lines + parse_lines(
            session, event_metadata, game_data, event, book, commit=commit, verbose=False,
        )
    except Exception as e:
        logger.error(red(f"Failed to get game data: {event.global_id} - {e}"))
        time.sleep(0.5)
    return basic_lines


@cachetools.func.ttl_cache(maxsize=conf.CACHE_MAX_SIZE, ttl=2*60)
def get_data_by_tournament_id(tournament_id: int) -> Dict[int, dict]:
    """Get data by tournament id."""
    # Need to get
    scraper = bw.get_scraper()
    scraper.headers["Accept"] = "application/json, text/plain, */*"
    scraper.headers["Host"] = "frame.betwhale.ag"
    scraper.headers["Referer"] = "https://frame.betwhale.ag/sport"
    resp = scraper.get(
        bw.TOURNAMENT_URL.format(tournament_id),
        proxies=conf.BetWhale.PROXY.get_dict(conf.BetWhale.USE_PROXY),
    )

    if resp.status_code != 200:
        logger.error(f"Failed to get event: {tournament_id} - {resp.status_code} - {resp.text[:30]}")
        raise ValueError(f"Failed to get event: {tournament_id} - {resp.status_code} - {resp.text[:30]} - {resp.url}")
    data = resp.json()  # List of dicts of games
    return {game["ID"]: game for game in data}


@cachetools.func.ttl_cache(maxsize=conf.CACHE_MAX_SIZE, ttl=conf.CACHE_TTL)
def get_data_by_game(game_id: int) -> dict:
    """Get data by global id."""
    scraper = bw.get_scraper()
    scraper.headers["Accept"] = "application/json, text/plain, */*"
    scraper.headers["Host"] = "frame.betwhale.ag"
    scraper.headers["Referer"] = "https://frame.betwhale.ag/sport"

    resp = scraper.get(
        bw.GAME_URL.format(game_id),
        proxies=conf.BetWhale.PROXY.get_dict(conf.BetWhale.USE_PROXY),
    )
    if resp.status_code == 429:
        logger.error(f"Rate limited: {resp.status_code} - {resp.text[:50]}")
        time.sleep(3)
        raise ValueError(f"Rate limited: {resp.status_code} - {resp.text[:50]}")

    if resp.status_code != 200:
        # logger.error(f"Failed to get game data: {game_id} - {resp.status_code} - {resp.text[:50]}")
        raise ValueError(f"Failed to get game data: {game_id} - {resp.status_code} - {resp.text[:50]}")
    return resp.json()[0]


def parse_lines(
    session: Session,
    event_metadata: dict,
    event_data: dict,
    match_event: Event,
    book: Book,
    commit: bool = False,
    verbose: bool = True,
    **kwargs,
) -> List[Line]:
    """Parse the lines and add to DB.

    event_data is a dict of:
    {
        "ID": 3372564,
        "ActiveMarkets": [
            {
                "ID": 51850766,
                "Name": "Points Spread",
                "EventID": 3372564,
                "MarketTypeID": 1,
                "SpecialViewType": 2,
                "PreviewType": 4,
                "BettingAvailability": 1,
                "HasAlternativeLines": true,
                "MarketSpecifications": "0-2-3-2-3"
            },
            ...
        ],
        "ActiveOdds": [
            {
                "ID": 358641637,
                "Value": 1.91,
                "MarketID": 51850766,
                "MatchID": 3372564,
                "Title": "Duquesne",
                "Name": "2",
                "TitleSuffix": "+2",
                "SpecialBetValue": "-2",
                "HeaderType": 1,
                "BettingAvailability": 1
            },
            ...
        ]
    }
    """
    output = []
    sport = leagues.Sport(match_event.sport.name.upper())
    markets_map = {x["ID"]: x for x in event_data["ActiveMarkets"]}
    # Get unique names for each marketid
    market_line_names: Dict[int, Set[str]] = {x["ID"]: set() for x in event_data["ActiveMarkets"]}
    for line in event_data["ActiveOdds"]:
        # market = markets_map[line["MarketID"]]
        market_line_names[line["MarketID"]].add(line["Title"].strip())

    for line in event_data["ActiveOdds"]:
        if line.get("Value", 0) <= 1.01 or line.get("BettingAvailability", 0) == 0:
            # Skip lines with no value
            continue
        market = markets_map[line["MarketID"]]
        market_name = _get_market(market["Name"], event_metadata, sport)
        if not market_name:
            # logger.debug(f"Skipping market: '{market['Name']}'")
            continue
        has_draw_line = (
            "Draw" in market_line_names[line["MarketID"]]
            # or "No Goal" in market_line_names[line["MarketID"]]
        )
        odds_american = odds.decimal_to_american(line["Value"])
        period = utils.clean_period_name(market["Name"], verbose=False)
        # All soccer games are "Reg" period
        if (
            sport in [leagues.Sport.SOCCER]
            and period == "Game"
        ):
            period = "Reg"
        # print(f"Period: {market['Name']} --> {period}")
        try:
            if market_name == const.Market.DOUBLE_CHANCE:
                # DoubleChance has 2 moneyline outcomes split by "/"
                # Eiether 1X or 12 or X2
                if line["Title"] == "1X":
                    line_name = f"{event_metadata['home_team']} or Draw"
                elif line["Title"] == "12":
                    line_name = f"{event_metadata['home_team']} or {event_metadata['away_team']}"
                elif line["Title"] == "X2":
                    line_name = f"Draw or {event_metadata['away_team']}"
                else:
                    logger.error(red(f"Bad double chance line: {line}"))
                    line_name = "Unknown"
            else:
                if sport == leagues.Sport.BASEBALL:
                    # Fix lines like: 'Los Angeles Angels (Patrick Sandoval)'
                    line_name = utils.clean_name(line["Title"].split("(")[0].strip(), sport)
                else:
                    line_name = utils.clean_name(line["Title"].strip(), sport)
        except Exception as e:
            logger.error(f"Bad line data: {line} - {e}")
            continue
        value = float(line.get("TitleSuffix") or 0)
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
            )
        new_line.last_odds = odds_american
        new_line.outcome_id = line["ID"]
        new_line.price_id = line["Value"]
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


def _get_market(market_name: str, event_metadata: dict, sport: leagues.Sport) -> str:
    """Get the market data.

    Some markets we have to specifically parse:
    - "[Optional Period]{TEAM_NAME} To Keep A Clean Sheet": "{CLEANED_TEAM_NAME} clean sheet"
    - "[Optional Period]{TEAM_NAME} Totals": "Total - {CLEANED_TEAM_NAME}"
    - "[Optional Period]{TEAM_NAME} Total Goals": "Total - {CLEANED_TEAM_NAME}"
    - "[Optional Period]{TEAM_NAME} Total Points": "Total - {CLEANED_TEAM_NAME}"
    """
    # Clean the market name
    for team_name in [event_metadata["home_team_raw"], event_metadata["away_team_raw"]]:
        if "To Keep A Clean Sheet" in market_name and team_name in market_name:
            return f"{utils.clean_name(team_name, sport)} clean sheet"
        if (
            f"{team_name} Totals" in market_name or
            f"{team_name} Total Goals" in market_name or
            f"{team_name} Total Points" in market_name or
            f"{team_name} Total Games" in market_name or
            f"{team_name} Total Runs" in market_name or
            f"{team_name} Points" in market_name
        ):
            return f"Total - {utils.clean_name(team_name, sport)}"
        if f"{team_name} Win To Nil" in market_name:
            return f"{utils.clean_name(team_name, sport)} Win To Nil"
        if (
            f"{team_name} Number Of Goals" in market_name or
            f"{team_name} Highest Scoring Half" in market_name or
            "[Away Team]" in market_name or
            "[Home Team]" in market_name or
            "Total Sixes " in market_name or
            f"Player To Score Most" in market_name or
            f"{team_name} To Score" in market_name or
            f"{team_name} To Win At Least One Half" in market_name or
            f"{team_name} Goals Odd/Even" in market_name or
            "European Handicap" in market_name or
            "Goal After " in market_name or
            "Goal Before " in market_name or
            "Total Bases - " in market_name or
            "Total Pitcher Outs -" in market_name or
            "Total Pitcher Walks -" in market_name or
            "Total Hits Allowed -" in market_name or
            "Total Earned Runs -" in market_name or
            "Total Strikeouts -" in market_name
        ):
            return ""
        if f"{team_name} Total Corner" in market_name:
            return f"{utils.clean_name(team_name, sport)} Total Corners"
        if f"{team_name} No Bet" in market_name:
            return f"{utils.clean_name(team_name, sport)} No Bet"
        if f"{team_name} To Win Either Half" in market_name:
            return f"{utils.clean_name(team_name, sport)} To Win Either Half"
        if f"{team_name} To Score In Both Halves" in market_name:
            return f"{utils.clean_name(team_name, sport)} To Score In Both Halves"
    return utils.clean_market(market_name, sport, verbose=2)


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
            Event.betwhale_link.isnot(None),
            Event.start_date > dt.datetime.utcnow(),
        ).all()
        for event in events:
            print(event)
            lines = get_event_lines(session, event, commit=commit)
