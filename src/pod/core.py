"""Module for using Pinnacle Odds Dropper.

pinnacleoddsdropper.com/terminal
"""
import requests

ALERT_URL = "https://pod-dolphin.fly.dev/alerts/{user_id}?dropNotificationsCursor={last_alert_id}"

# TODO - save these and get most recent
_LAST_ALERT_ID = "1707232802785-0"
_USER_ID = "user_2bxKfWjhrqqy3ZA6uvclDvzIXnc"


def get_alerts(alert_id: str = _LAST_ALERT_ID):
    resp = requests.get(ALERT_URL.format(user_id=_USER_ID, last_alert_id=alert_id))

    if not resp.ok:
        print(f"Response Not okay: {resp.reason}")
        return []
    rows = resp.json()["data"]
    return rows

