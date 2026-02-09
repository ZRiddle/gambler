"""
Module for using Pinnacle Odds Dropper.

pinnacleoddsdropper.com/terminal
"""
import cachetools.func
import dataclasses as dc
import os
import json
from typing import List

import grequests
import cloudscraper
import requests

from src import global_config as conf
from src import leagues, const, utils
from src.bet.utils import red
from src.utils import odds
from src.db.pod_alert import PodAlert, get_period

_USER_ID = os.environ.get("POD_USER_ID")
ALERT_URL = "https://swordfish-production.up.railway.app/alerts/{user_id}"
EVENT_URL = 'https://www.pinnacleoddsdropper.com/api/trpc/events.getEvent?batch=1&input=%7B%220%22%3A%7B%22json%22%3A%22events%3A{event_id}%22%7D%7D'
TOKEN_URL = "https://clerk.pinnacleoddsdropper.com/v1/client/sessions/{sess_id}/tokens?_clerk_js_version=4.73.2"

if not _USER_ID:
    print(red(f"env variable 'POD_USER_ID' not found. Please export it."))
from src.const import token_path
_AUTH_TOKEN_FILEPATH = token_path("pod")

SPORT_ID_LOOKUP = {
    1: leagues.Sport.FOOTBALL,
    2: leagues.Sport.SOCCER,
    3: leagues.Sport.TENNIS,
    4: leagues.Sport.BASKETBALL,
    5: leagues.Sport.HOCKEY,
    6: leagues.Sport.VOLLEYBALL,
    7: leagues.Sport.HANDBALL,
    8: leagues.Sport.MMA,
    9: leagues.Sport.BASEBALL,
}

def get_scraper(**kwargs):
    """Get a cloudscraper."""
    scraper = cloudscraper.create_scraper(
        browser={
            'browser': 'chrome',
            'platform': 'ios',
            'mobile': True
        },
        **kwargs
    )
    scraper.headers["Dnt"] = "1"
    return scraper


def _load_cookies():
    """load cookies from .pod_auth_token file."""
    if not os.path.exists(_AUTH_TOKEN_FILEPATH):
        raise ValueError(f"Auth token file not found: {_AUTH_TOKEN_FILEPATH}")
    with open(_AUTH_TOKEN_FILEPATH, "r") as f:
        return json.load(f)


@dc.dataclass
class EventMetaData:
    """Event Meta Data."""
    event_id: int
    event_name: str
    sport: leagues.Sport
    sport_id: int
    start_time: int
    time_to_game_seconds: int
    home_team: str
    away_team: str
    league_name: str


class PodScraper:
    def __init__(self):
        self.scraper = get_scraper()
        try:
            self.cookies = _load_cookies()
            try:
                self.refresh_session()
            except ValueError as e:
                print(f"PodScraper: Failed to refresh session: {e}")
        except:
            print(f"PodScraper broke loading cookies.")

    def refresh_session(self):
        """Refresh the session token."""
        for name, value in self.cookies.items():
            self.scraper.cookies.set_cookie(requests.cookies.create_cookie(name=name, value=str(value)))
        resp = self.scraper.post(TOKEN_URL.format(sess_id=self.cookies["sess_id"]))
        if resp.status_code != 200:
            raise ValueError(f"Failed to refresh session: {resp.status_code} - {resp.text}")
        session_id = resp.json()["jwt"]
        self.cookies["__session"] = session_id
        for name, value in self.cookies.items():
            self.scraper.cookies.set_cookie(requests.cookies.create_cookie(name=name, value=str(value)))

    @cachetools.func.ttl_cache(maxsize=conf.CACHE_MAX_SIZE, ttl=conf.CACHE_TTL_SHORT)
    def _get_event_data(self, event_id: int) -> dict:
        """Get event data."""
        resp = self.scraper.get(EVENT_URL.format(event_id=event_id))
        if resp.status_code != 200:
            self.refresh_session()
            resp = self.scraper.get(EVENT_URL.format(event_id=event_id))

        if resp.status_code != 200:

            return {}
        return resp.json()[0]["result"]["data"]["json"]["document"]["value"]

    def get_event_data(self, event_id: int) -> List[PodAlert]:
        """Get event data."""
        output = []
        data = self._get_event_data(event_id)
        if not data or "sport_id" not in data:
            return output  # Return empty list if API returned no data
        sport = SPORT_ID_LOOKUP.get(data["sport_id"])
        home_team = data["home"]
        away_team = data["away"]
        time_to_game_seconds = int((data["starts"] - data["updatedAt"])/1000)
        meta_data = EventMetaData(
            event_id=event_id,
            event_name=utils.clean_event_name(f"{home_team} vs {away_team}", sport),
            sport=sport,
            sport_id=data["sport_id"],
            start_time=data["starts"],
            time_to_game_seconds=time_to_game_seconds,
            home_team=home_team,
            away_team=away_team,
            league_name=utils.clean_league_name(data["league_name"]),
        )

        for period_raw, period_data in data["periods"].items():
            period = get_period(period_data["number"], sport, meta_data.league_name)
            rows = _parse_rows(meta_data, period, period_data)
            output.extend(rows)

        min_limit = conf.MIN_PINNACLE_LIMIT[sport][0]
        return [pa for pa in output if pa.bet_limit >= min_limit]


def _parse_rows(meta_data: EventMetaData, period: str, period_data: dict) -> List[PodAlert]:
    """Parse rows."""
    output = []
    money_line_limit = period_data["meta"].get("max_money_line", 0)
    team_total_limit = period_data["meta"].get("max_team_total", 0)
    output.extend(
        _parse_money_lines(meta_data, period, period_data["money_line"], money_line_limit)
    )
    output.extend(
        _parse_spreads(meta_data, period, period_data["spreads"])
    )
    output.extend(
        _parse_totals(meta_data, period, period_data["totals"])
    )
    output.extend(
        _parse_team_totals(meta_data, period, period_data["team_total"], team_total_limit)
    )
    return output


def _parse_money_lines(
    meta_data: EventMetaData,
    period: str,
    money_lines: dict,
    bet_limit: int,
) -> List[PodAlert]:
    """Parse money lines.

    input: {home: 1.724, draw: 3.87, away: 4.9}

    compute no-vig lines by converting to probs, then dividing by sum, then converting back
    """
    market_name = const.Market.MONEYLINE
    if "(Corners)" in meta_data.home_team:
        market_name = const.Market.CORNERS_MONEYLINE
    elif "(Shots On Goal)" in meta_data.home_team:
        market_name = const.Market.MONEYLINE_SHOTS_ON_GOAL
    elif "(Bookings)" in meta_data.home_team:
        market_name = const.Market.BOOKINGS_MONEYLINE
    output = []
    if not money_lines:
        return output
    odds_raw = [money_lines["home"], money_lines["away"]]
    if money_lines.get("draw"):
        odds_raw.append(money_lines["draw"])
    no_vig_odds = odds.compute_no_vig_odds_additive(odds_raw)
    outcomes = [
        utils.clean_name(meta_data.home_team, meta_data.sport),
        utils.clean_name(meta_data.away_team, meta_data.sport),
        "Draw",
    ]
    for outcome, no_vig in zip(outcomes, no_vig_odds):
        alert = PodAlert(
            sport_id=meta_data.sport_id,
            game_start_timestamp=meta_data.start_time,
            time_to_game_seconds=meta_data.time_to_game_seconds,
            league=meta_data.league_name,
            event_name=meta_data.event_name,
            period=period,
            market=market_name,
            outcome=outcome,
            points="0",
            no_vig_price=no_vig,
            pod_event_id=meta_data.event_id,
            bet_limit=bet_limit,
            perc_change=0,
        )
        output.append(alert)
    return output


def _parse_spreads(
    meta_data: EventMetaData,
    period: str,
    spreads: dict,
) -> List[PodAlert]:
    """Parse spreads.

    input: {
        '0.25': {'hdp': 0.25, 'home': 1.746, 'away': 2.11, 'max': 750},
        ...
    }
    """
    output = []
    if not spreads:
        return output
    market_name = const.Market.SPREAD
    if "(Corners)" in meta_data.home_team:
        market_name = const.Market.CORNERS_SPREAD
    elif "(Shots On Goal)" in meta_data.home_team:
        market_name = const.Market.SPREAD_SHOTS_ON_GOAL
    elif "(Bookings)" in meta_data.home_team:
        market_name = const.Market.BOOKINGS_SPREAD
    if meta_data.sport == leagues.Sport.VOLLEYBALL:
        if "(Points)" not in meta_data.home_team:
            # Default for VolleyBall is Set spread and total.
            market_name = const.Market.SET_SPREAD
    if meta_data.sport == leagues.Sport.TENNIS:
        if "(Games)" not in meta_data.home_team:
            # Default for Tennis is Set spread and total.
            market_name = const.Market.SET_SPREAD
    for row in spreads.values():
        # For each row, add a home line and away line.
        no_vig = odds.compute_no_vig_odds_additive([row["home"], row["away"]])
        points = row["hdp"]
        # Home Spread
        output.append(
            PodAlert(
                sport_id=meta_data.sport_id,
                game_start_timestamp=meta_data.start_time,
                time_to_game_seconds=meta_data.time_to_game_seconds,
                league=meta_data.league_name,
                event_name=meta_data.event_name,
                period=period,
                market=market_name,
                outcome=utils.clean_name(meta_data.home_team, meta_data.sport),
                points=points,
                no_vig_price=no_vig[0],
                pod_event_id=meta_data.event_id,
                bet_limit=row["max"],
                perc_change=0,
            )
        )
        # Away Spread
        output.append(
            PodAlert(
                sport_id=meta_data.sport_id,
                game_start_timestamp=meta_data.start_time,
                time_to_game_seconds=meta_data.time_to_game_seconds,
                league=meta_data.league_name,
                event_name=meta_data.event_name,
                period=period,
                market=market_name,
                outcome=utils.clean_name(meta_data.away_team, meta_data.sport),
                points=points*-1,  # Away Spread has flipped points
                no_vig_price=no_vig[1],
                pod_event_id=meta_data.event_id,
                bet_limit=row["max"],
                perc_change=0,
            )
        )
    return output


def _parse_totals(
    meta_data: EventMetaData,
    period: str,
    totals: dict,
) -> List[PodAlert]:
    """Parse totals.

    input: {
        '2.25': {'points': 2.25, 'over': 1.943, 'under': 1.877, 'max': 750},
        ...
    }
    """
    output = []
    if not totals:
        return output
    market_name = const.Market.TOTAL
    if "(Corners)" in meta_data.home_team:
        market_name = const.Market.CORNERS_TOTAL
    elif "(Shots On Goal)" in meta_data.home_team:
        market_name = const.Market.TOTAL_SHOTS_ON_GOAL
    elif "(Bookings)" in meta_data.home_team:
        market_name = const.Market.BOOKINGS_TOTAL
    if meta_data.sport == leagues.Sport.VOLLEYBALL:
        if "(Points)" not in meta_data.home_team:
            # Default for VolleyBall is Set spread and total.
            market_name = const.Market.SET_TOTAL
    if meta_data.sport == leagues.Sport.TENNIS:
        if "(Games)" not in meta_data.home_team:
            # Default for Tennis is Set spread and total.
            market_name = const.Market.SET_TOTAL
    for row in totals.values():
        # For each row, add an over and under line.
        no_vig = odds.compute_no_vig_odds_additive([row["over"], row["under"]])
        points = row["points"]
        # Over Total
        output.append(
            PodAlert(
                sport_id=meta_data.sport_id,
                game_start_timestamp=meta_data.start_time,
                time_to_game_seconds=meta_data.time_to_game_seconds,
                league=meta_data.league_name,
                event_name=meta_data.event_name,
                period=period,
                market=market_name,
                outcome="Over",
                points=points,
                no_vig_price=no_vig[0],
                pod_event_id=meta_data.event_id,
                bet_limit=row["max"],
                perc_change=0,
            )
        )
        # Under Total
        output.append(
            PodAlert(
                sport_id=meta_data.sport_id,
                game_start_timestamp=meta_data.start_time,
                time_to_game_seconds=meta_data.time_to_game_seconds,
                league=meta_data.league_name,
                event_name=meta_data.event_name,
                period=period,
                market=market_name,
                outcome="Under",
                points=points,
                no_vig_price=no_vig[1],
                pod_event_id=meta_data.event_id,
                bet_limit=row["max"],
                perc_change=0,
            )
        )
    return output


def _parse_team_totals(
    meta_data: EventMetaData,
    period: str,
    totals: dict,
    bet_limit: int,
) -> List[PodAlert]:
    """Parse totals.

    input: {
        'home': {'points': 0.5, 'over': 1.42, 'under': 2.87},
        'away': {'points': 1.5, 'over': 2.6, 'under': 1.497}
    }
    """
    output = []
    if not totals:
        return output
    market_name = const.Market.TOTAL
    if "(Corners)" in meta_data.home_team:
        market_name = const.Market.CORNERS_TOTAL
    elif "(Shots On Goal)" in meta_data.home_team:
        market_name = const.Market.TOTAL_SHOTS_ON_GOAL
    elif "(Bookings)" in meta_data.home_team:
        market_name = const.Market.BOOKINGS_TOTAL

    for team, row in totals.items():
        if not row:
            continue
        # For each row, add an over and under line.
        no_vig = odds.compute_no_vig_odds_additive([row["over"], row["under"]])
        points = row["points"]
        team_name = meta_data.home_team if team == "home" else meta_data.away_team
        team_market_name = f"{market_name} - {utils.clean_name(team_name, meta_data.sport)}"
        # Over Total
        output.append(
            PodAlert(
                sport_id=meta_data.sport_id,
                game_start_timestamp=meta_data.start_time,
                time_to_game_seconds=meta_data.time_to_game_seconds,
                league=meta_data.league_name,
                event_name=meta_data.event_name,
                period=period,
                market=team_market_name,
                outcome="Over",
                points=points,
                no_vig_price=no_vig[0],
                pod_event_id=meta_data.event_id,
                bet_limit=bet_limit,
                perc_change=0,
            )
        )
        # Under Total
        output.append(
            PodAlert(
                sport_id=meta_data.sport_id,
                game_start_timestamp=meta_data.start_time,
                time_to_game_seconds=meta_data.time_to_game_seconds,
                league=meta_data.league_name,
                event_name=meta_data.event_name,
                period=period,
                market=team_market_name,
                outcome="Under",
                points=points,
                no_vig_price=no_vig[1],
                pod_event_id=meta_data.event_id,
                bet_limit=bet_limit,
                perc_change=0,
            )
        )
    return output


def get_alerts(alert_id: str = None):
    url = ALERT_URL.format(user_id=_USER_ID)
    if alert_id:
        url += f"?dropNotificationsCursor={alert_id}"
    if conf.LAST_OPENING_LINE_ID:
        url += f"&openingLineNotificationsCursor={conf.LAST_OPENING_LINE_ID}"
    resp = requests.get(url)

    if not resp.ok:
        print(f"Response Not okay: {resp.reason}")
        return []
    rows = resp.json()["data"]
    return rows


pod_scraper = PodScraper()


if __name__ == "__main__":
    from src.db import get_session
    scraper = PodScraper()
    # Get most recent alert and lookup event data
    with get_session() as session:
        alert = session.query(PodAlert).order_by(PodAlert.id.desc()).first()
        print(f"Getting event data for: {alert.event_name} - {alert.pod_event_id}")
        new_rows = scraper.get_event_data(alert.pod_event_id)
        for row in new_rows:
            print(row)
