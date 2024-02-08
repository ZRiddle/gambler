"""Fetch recent alerts and save them to DB."""
from typing import List

from sqlalchemy import or_, and_
from sqlalchemy.orm import Session

from src.bet.utils import magenta
from src.db import Event, PodAlert, get_session, Team
from src import pod
from src.bovada.scrape import find_event_lines


def _info(msg: str):
    pod.logger.info(f"{magenta('[POD]')} {msg}")


def get_alerts():
    """Get recent alerts and save them to db."""
    with get_session() as session:
        last_id = PodAlert.get_last_id(session) or pod.LAST_ALERT_ID
        new_alerts = pod.get_alerts(last_id)
        _info(f"Got {len(new_alerts)} new alerts")
        _parse_alerts(new_alerts, session)


def _parse_alerts(new_alerts: List[dict], session: Session):
    for alert in new_alerts:
        alert_id = alert["id"]
        if PodAlert.get_by_id(session, alert_id):
            _info(f"Alert {alert_id} already exists")
            continue
        new_alert = PodAlert.create_from_dict(session, alert)
        _info(f"Saving new alert {new_alert}")
        matches = find_matching_events(session, new_alert)
        for match in matches:
            lines = find_event_lines(session, match[0], new_alert)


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
            # Match sport
            and_(Event.sport_id == alert.sport_id,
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
        _info(f"  - Match ({score}):\t{match}")

    return [(m, s) for m, s in zip(matches, scores)]


def score_match(match: Event, alert: PodAlert, team1_name: str, team2_name: str) -> float:
    """Score a match."""
    home, away = alert.event_name.split(" vs ")
    score = 0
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


if __name__ == "__main__":
    get_alerts()
    print("Done!")
