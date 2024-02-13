"""Scrape data from Bovada's website."""
import dataclasses as dc
import datetime as dt
import time
from typing import List, Optional, Dict

import grequests
import requests
from sqlalchemy.orm import Session

from src import leagues, utils, odds
from src.bet.utils import green, magenta, yellow
from src.bovada import logger
from src.bovada import core as bv
from src.bovada.bet import get_bet_status_update
from src.db import get_session, Book, Sport, Event, Line, Team, PodAlert, Bet
from src.proxy import get_smart_proxy_dict

_USE_PROXY = True
_SCRAPE_LINES = False
_BATCH_SIZE = 1000
_FETCH_BY_LEAGUE = False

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


@dc.dataclass
class League:
    sport: leagues.Sport
    link: str
    name: str
    num_events: int


def _get_url(sport: leagues.Sport, offset: int = 0, limit: int = _BATCH_SIZE) -> str:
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
    if _USE_PROXY:
        resp = requests.get(url, headers=bv.HEADERS, proxies=get_smart_proxy_dict(), verify=False)
    else:
        resp = requests.get(url, headers=bv.HEADERS, verify=False)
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
    url = bv.INFO_URL.format(sport.name.lower())
    if sport == leagues.Sport.MMA:
        url = bv.INFO_URL.format("ufc-mma")
    if _USE_PROXY:
        resp = requests.get(url, headers=bv.HEADERS, proxies=get_smart_proxy_dict(), verify=False)
    else:
        resp = requests.get(url, headers=bv.HEADERS, verify=False)
    if not resp.ok:
        logger.error(f"Failed to get data for {sport}")
        return 0
    json_data = resp.json()
    try:
        return json_data["current"]["numEvents"]
    except:
        print(f"Bad data: {json_data}")
        raise ZeroDivisionError


def _fetch_data(url) -> requests.Response:
    """Fetch data for a list of sports."""
    if _USE_PROXY:
        return requests.get(url, headers=bv.HEADERS, proxies=get_smart_proxy_dict(), verify=False)
    return requests.get(url, headers=bv.HEADERS, verify=False)


def scrape_lines(commit: bool = True) -> List[Line]:
    """Scrape lines from Bovada's website."""
    output = []
    logger.info("Fetching data")
    with get_session() as session:
        book = Book.get(session, name=bv.SITE_NAME)
        for sport in _SPORTS_TO_SCRAPE:
            output.extend(scrape_sport(session, book, sport))
        if commit:
            session.commit()
            logger.info("Committed all lines to the database")
    return output


def scrape_sport(
    session: Session,
    book: Book,
    sport: leagues.Sport,
) -> List[Line]:
    """Scrape lines for a specific sport."""
    num_events = _fetch_num_events(sport)
    all_events = []
    logger.debug(f"{sport.capitalize()}: {num_events} events")
    if _FETCH_BY_LEAGUE:
        return _scrape_by_league(session, book, sport)
    offset = 0
    while offset < num_events + _BATCH_SIZE/2:
        time.sleep(0.2)
        all_events.extend(_scrape_sport(session, book, sport, offset))
        offset += _BATCH_SIZE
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
    logger.debug(f"{sport.capitalize()}:\t[{league.name}] Parsing {league.num_events} events")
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
    # _debug(f"Parsing {len(json_data)} leagues for sport {sport.capitalize()}")
    num_events = 0
    for group in json_data:
        league = _parse_league_name(group, sport)
        for event_data in group["events"]:
            num_events += 1
            event_name = utils.clean_event_name(event_data["description"].strip(), sport)
            team1_name, team2_name = event_name.split(" vs ")
            team1 = Team.get_or_create(session, commit=True, verbose=True, name=team1_name, sport_id=sport_id)
            team2 = Team.get_or_create(session, commit=True, verbose=True, name=team2_name, sport_id=sport_id)
            new_event = Event.get_or_create(
                session,
                verbose=True,
                commit=True,
                start_date=dt.datetime.fromtimestamp(event_data["startTime"] / 1000),
                sport_id=sport_id,
                team1_id=team1.id,
                team2_id=team2.id,
            )
            new_event.name = event_name
            new_event.league = league
            new_event.bovada_link = bv.WEBSITE_URL.format(event_data.get("link"))
            if _SCRAPE_LINES:
                output.extend(parse_lines(session, event_data, new_event, book.id))
    logger.debug(f"{sport.capitalize()}: Parsed {num_events} events")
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


def _is_value_match(line: Line, alert: PodAlert) -> bool:
    """Check if the line value matches the alert."""
    if line.market == "MoneyLine":
        return True
    if line.market == "Spread":
        return abs(abs(float(line.value)) - abs(float(alert.points))) < 1
    # Otherwise Total
    return abs(abs(float(line.value)) - abs(float(alert.points))) <= 1


def _is_name_match(name1: str, name2: str) -> bool:
    name1 = name1.lower()
    name2 = name2.lower()
    return (
        name1 == name2
        or name1 in name2
        or name2 in name1
        or all([word in name2 for word in name1.split(" ")])
        or all([word in name1 for word in name2.split(" ")])
    )


def get_event_data(web_url: str) -> list:
    """Get lines for a specific event."""
    url = bv.EVENT_URL.format(web_url.split("sports/")[-1])
    resp = requests.get(url, headers=bv.HEADERS)
    if resp.status_code != 200:
        logger.error(f"Failed ({resp.reason}) to get event lines for {url}")
        return []
    return resp.json()


def refresh_league_data(session: Session, sport: leagues.Sport, event_url: str):
    """Refresh league data."""
    book = Book.get(session, name=bv.SITE_NAME)
    url_args = event_url.split("sports/")[-1]
    url_args = url_args[:url_args.rfind("/")]
    resp = _fetch_data(bv.BASE_URL.format(url_args))
    if resp is None or not resp.ok:
        logger.error(f"Failed to get league data for {bv.BASE_URL.format(url_args)}")
        return

    _parse_json_data(session, book, sport, resp.json())
    session.commit()


def find_event_lines(
    session: Session,
    event: Event,
    alert: PodAlert,
    only_return_profitable: bool = False,
):
    book_id = Book.get_id_by_name(session, bv.SITE_NAME)
    json_data = get_event_data(event.bovada_link)
    # if not json_data:
    #     # Try to refresh the event link
    #     refresh_league_data(session, leagues.Sport(alert.sport.name.upper()), event.bovada_link)
    #     json_data = get_event_data(event.bovada_link)
    # Parse lines
    try:
        event_data = json_data[0]["events"][0]
    except:
        logger.error(f"Bad data for event: {event}, data={json_data}")
        return []
    lines = parse_lines(session, event_data, event, book_id, verbose=False)

    hours_until_game = (alert.game_start_timestamp/1000 - dt.datetime.now().timestamp()) / 3600
    price = alert.no_vig_price
    value_txt = "   0"
    if alert.points:
        value_txt = f"{alert.points}"
        if float(alert.points) > 0:
            value_txt = f"+{alert.points}"
    if price > 0:
        price = f"+{price}"
    logger.info(magenta(
        f"[{alert.market}]\t{value_txt}\t"
        f"{price} "
        f"| {alert.period.rjust(4)} "
        f"| {alert.outcome} | Starts in {hours_until_game:.2f}h"
    ))
    matching_lines = []
    for line in lines:

        is_match = (
            line.market == alert.market
            and line.period == alert.period
            and _is_name_match(line.name, alert.outcome)
            and _is_value_match(line, alert)
        )
        value_txt = ""
        if line.value:
            plus = ""
            if float(line.value) > 0:
                plus = "+"
            value_txt = f"\t{plus}{line.value}"
        odds_text = line.last_odds
        if odds_text > 0:
            odds_text = f"+{odds_text}"
        if is_match:
            ev = odds.compute_ev_profit(int(line.last_odds), int(alert.no_vig_price))
            logger.info(green(f"[{line.market}]{value_txt}\t{odds_text} | {line.period.rjust(4)} | {line.name} | {ev*100:.1f}%"))
            if only_return_profitable and ev < 0.01:
                continue
            matching_lines.append(line)
        elif line.market == alert.market and line.period == alert.period:
            logger.info(yellow(f"[{line.market}]{value_txt}\t{odds_text} | {line.period.rjust(4)} | {line.name}"))
    session.commit()
    return matching_lines


def _parse_txn_response(json_data: dict) -> Dict[str, dict]:
    """Parse transaction response."""
    output = {}
    logger.debug(f"Got {len(json_data['items'])} txns")
    for row in json_data["items"]:
        refs = row["aggregate"].get("wallet", {}).get("references", [""])
        if not refs:
            continue
        ref_id = refs[0]
        outcome = row["aggregate"].get("sports")
        if not outcome:
            # Usually a deposit or withdrawal
            continue
        if outcome["txType"] == "Settled":
            # Only add settled bets
            output[ref_id] = {
                "ref_id": ref_id,
                "risk": outcome["risk"],
                "win": outcome["win"],
                "outcome": outcome.get("outcome", "Pending"),
            }
    return output


def update_bets_from_txns(date_filter: Optional[str] = None):
    """Get bet status update."""
    if not date_filter:
        date_filter = (dt.datetime.now() - dt.timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    url = bv.TRANSACTION_HISTORY_URL.format(token=bv.get_auth_token(), date_filter=date_filter)
    resp = requests.get(url, headers=bv.get_headers_with_auth(), cookies=bv.get_cookies_with_auth())
    if not resp.ok:
        logger.error(f"Failed to get transaction history: {resp.status_code} - {resp.text}")
        return

    txns = _parse_txn_response(resp.json())
    update_count = 0
    pending_count = 0
    with get_session() as session:
        bets_to_update = session.query(Bet).filter(Bet.is_winner.is_(None)).all()
        for bet in bets_to_update:
            if bet.status == "PLACING":
                # Try to update the status
                status, ref_id = get_bet_status_update(bet.bet_id)
                bet.status = status
                bet.ref_id = ref_id

            txn = txns.get(bet.ref_id)
            if not txn:
                # logger.info(f"Bet {bet} not found in txns")
                pending_count += 1
                continue

            if txn["outcome"] in ["Win", "Loss"]:
                # logger.info(f"Updating bet {bet} with outcome {txn['outcome']}")
                bet.is_winner = txn["outcome"] == "Win"
                update_count += 1
        session.commit()
    logger.info(f"{update_count} rows updated.")
    logger.info(f"{pending_count} rows still pending.")


if __name__ == "__main__":
    scrape_lines()
    logger.info("Done!")
