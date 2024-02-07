"""Fetch recent alerts and save them to DB."""
from typing import List

from sqlalchemy.orm import Session

from src.bet.utils import magenta
from src.db import PodAlert, Sport, get_session
from src import pod


def _info(msg: str):
    pod.logger.info(f"{magenta('[POD]')} {msg}")


def get_alerts():
    """Get recent alerts and save them to db."""
    with get_session() as session:
        last_id = PodAlert.get_last_id(session) or pod.LAST_ALERT_ID
        new_alerts = pod.get_alerts(last_id)
        _info(f"Got {len(new_alerts)} new alerts")
        _parse_alerts(new_alerts, session)
        session.commit()


def _parse_alerts(new_alerts: List[dict], session: Session):
    for alert in new_alerts:
        alert_id = alert["id"]
        if PodAlert.get_by_id(session, alert_id):
            _info(f"Alert {alert_id} already exists")
            continue
        _info(f"Saving new alert {alert_id}")
        PodAlert.create_from_dict(session, alert)


if __name__ == "__main__":
    get_alerts()
    print("Done!")
