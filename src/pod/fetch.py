"""Fetch recent alerts and save them to DB."""
import datetime as dt
import time
from typing import List

from sqlalchemy import or_, and_
from sqlalchemy.orm import Session

from src.db import Event, PodAlert, get_session, Team, Bet
from src import pod
from src.pod import maps
import src.betonline.scrape
import src.bovada.scrape
import src.everygame.scrape


# TODO move to a config
RE_SCRAPE_MINUTES = 20  # Re-scrape lines every X minutes
RE_AUTH_MINUTES = 10  # Re-check authentications every X minutes
DEFAULT_BET_AMOUNT = 30
BET_AMOUNT_LARGE_ODDS = 5
BET_AMOUNT_BY_SPORT_ID = {
    1: 25,  # Soccer
    2: 8,  # Tennis
}


def get_alerts(place_bets: bool = False):
    """Get recent alerts and save them to db."""
    with get_session() as session:
        last_id = PodAlert.get_last_id(session) or pod.LAST_ALERT_ID
        new_alerts = pod.get_alerts(last_id)
        pod.logger.info(f"Got {len(new_alerts)} new alerts")
        _parse_alerts(new_alerts, session, place_bets)


def _parse_alerts(new_alerts: List[dict], session: Session, place_bets: bool = False):
    for alert in new_alerts:
        alert_id = alert["id"]
        if PodAlert.get_by_id(session, alert_id):
            pod.logger.info(f"Alert {alert_id} already exists")
            continue
        new_alert = PodAlert.create_from_dict(session, alert)
        pod.logger.info(f"Saving new alert {new_alert}")
        if dt.datetime.fromtimestamp(new_alert.game_start_timestamp / 1000) < dt.datetime.now():
            pod.logger.info(f"Game is already over. Skipping match finding.")
            continue

        matches = find_matching_events(session, new_alert)
        for match, score in matches:
            if score > 3:
                pod.logger.info(f"  - Match ({score}):\t{match}")
                for site_name, find_lines_fcn in maps.FIND_LINES_FCN_BY_BOOK.items():
                    try:
                        lines = find_lines_fcn(session, match, new_alert, only_return_profitable=True)
                    except Exception as e:
                        pod.logger.error(f"Failed to find lines for {site_name}: {e}")
                        continue
                    if place_bets and len(lines) == 1:
                        line = lines[0]
                        bet_fcn = maps.BET_FCN_BY_BOOK.get(line.book.name.lower())
                        amount = BET_AMOUNT_BY_SPORT_ID.get(match.sport_id, DEFAULT_BET_AMOUNT)
                        if line.last_odds >= 250:
                            amount = BET_AMOUNT_LARGE_ODDS
                        if bet_fcn:
                            bet_fcn(
                                session,
                                line,
                                new_alert,
                                amount=amount,
                            )
                        else:
                            pod.logger.info(f"  - No bet function for {line.book.name}")


def find_matching_events(session: Session, alert: PodAlert) -> List[tuple[Event, float]]:
    """Find matching event for alert."""
    home, away = alert.event_name.split(" vs ")
    team1 = session.query(Team).filter(Team.name == home).first()
    team2 = session.query(Team).filter(Team.name == away).first()
    team1_id = team1.id if team1 else None
    team2_id = team2.id if team2 else None
    team1_name = team1.name if team1 else "_NA_"
    team2_name = team2.name if team2 else "_NA_"

    matches = (
        session.query(Event).filter(
            and_(
                # Match sport
                Event.sport_id == alert.sport_id,
                Event.bovada_link.is_not(None),
                # Match at least 1 team
                or_(
                    Event.team1_id == team1_id,
                    Event.team2_id == team2_id,
                    Event.team1_id == team2_id,
                    Event.team2_id == team1_id,
                )
            )
        ).all()
    )

    scores = []
    for match in matches:
        score = score_match(match, alert, team1_name, team2_name)
        scores.append(score)
    return [(m, s) for m, s in zip(matches, scores)]


def score_match(match: Event, alert: PodAlert, team1_name: str, team2_name: str) -> float:
    """Score a match."""
    home, away = alert.event_name.split(" vs ")
    score = 0
    # If it starts at the same time then +2
    # within 30m
    if abs(match.start_date.timestamp() - alert.game_start_timestamp/1000) <= 30*60:
        score += 2.1
    # Score based on home team
    if home.lower() == team1_name.lower() or home.lower() == team2_name.lower():
        score += 1
    elif (
        home.lower() in team1_name.lower() or
        team1_name.lower() in home.lower() or
        home.lower() in team2_name.lower() or
        team2_name.lower() in home.lower()
    ):
        score += 0.5
    # Score based on away team
    if away.lower() == team1_name.lower() or away.lower() == team2_name.lower():
        score += 1
    elif (
        away.lower() in team1_name.lower() or
        team1_name.lower() in away.lower() or
        away.lower() in team2_name.lower() or
        team2_name.lower() in away.lower()
    ):
        score += 0.5
    # Score based on league
    if alert.league.lower() == match.league.lower():
        score += 1
    elif alert.league.lower() in match.league.lower() or match.league.lower() in alert.league.lower():
        score += 1

    return score


def print_bet_stats():
    """"""
    with get_session() as session:
        bets = Bet.get_scored_bets(session)
        n_bets = len(bets)
        n_wins = sum(1 for b in bets if b.is_winner)
        risked = sum(b.bet_amount for b in bets)
        won = sum(b.to_win + b.bet_amount for b in bets if b.is_winner)

        pod.logger.info(f"Bets scored\t{n_bets:.0f}")
        pod.logger.info(f"Bets won\t{n_wins:.0f}")
        pod.logger.info(f"Risked\t\t${risked:.2f}")
        pod.logger.info(f"Net profit\t${won - risked:.2f}")
        pod.logger.info(f"ROI\t\t{(won - risked)/risked:.1%}")


def run(place_bets: bool = False, sleep_time: int = 5):
    """Run the fetcher."""
    time_since_scrape = time.time()
    time_since_auth = time.time()
    while True:
        if time.time() - time_since_auth >= RE_AUTH_MINUTES*60:
            time_since_auth = time.time()
            try:
                for _, auth_fcn in maps.SITE_AUTH_FCN.items():
                    auth_fcn()
            except:
                pass
        if time.time() - time_since_scrape >= RE_SCRAPE_MINUTES*60:
            time_since_scrape = time.time()
            try:
                src.bovada.scrape.scrape_lines()
                src.everygame.scrape.scrape_lines()
                src.betonline.scrape.scrape_lines()
            except:
                pod.logger.error("Failed to scrape lines")
        get_alerts(place_bets)
        # pod.logger.info(f"Sleeping for {sleep_time} seconds")
        time.sleep(sleep_time)


if __name__ == "__main__":
    run(place_bets=True)
