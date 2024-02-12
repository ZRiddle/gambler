import os
import time

import requests

from sqlalchemy.orm import Session

from src import odds
from src.db import Line, Bet, PodAlert, Book
from src.bovada import logger
from src.bovada.build_payload import build_payload
from src.bovada import core as bv

BOVADA_AUTH_TOKEN = "BOVADA_AUTH_TOKEN"


def get_auth_token() -> str:
    """Get Bovada auth token."""
    # TODO - figure out how to refresh token programatically
    return os.environ[BOVADA_AUTH_TOKEN]


def get_headers_with_auth() -> dict:
    """Get headers for Bovada API."""
    headers = {k: v for k, v in bv.HEADERS.items()}
    auth_token = get_auth_token()
    headers["Authorization"] = f"Bearer {auth_token}"
    headers["X-Session-Id"] = f"Bearer {auth_token}"
    headers["X-Channel"] = "desktop"
    return headers


def get_cookies_with_auth() -> dict:
    """Get cookies for Bovada API."""
    return {"sid": get_auth_token()}


def _parse_bet_id_from_response(response: requests.Response) -> str:
    """Parse bet id from response."""
    try:
        return response.json().get("key")
    except Exception as e:
        logger.error(f"Failed to parse bet id: {e}. Response: {response.json()}")
        return ""


def place_bet(
    session: Session,
    line: Line,
    amount: float,
    alert: PodAlert = None,
    wait_for_status_update: bool = True,
) -> Bet:
    """Place a bet."""
    payload = build_payload(line, amount)
    headers = get_headers_with_auth()
    book_id = Book.get_id_by_name(session, bv.SITE_NAME)

    new_bet = Bet(
        book_id=book_id,
        event_id=line.event_id,
        line_id=line.id,
        alert_id=alert.id if alert else None,
        bet_amount=amount,
        to_win=odds.compute_win_amount(amount, line.last_odds),
        odds=line.last_odds,
    )
    session.add(new_bet)
    session.commit()
    logger.info(f"Placing bet {new_bet} with amount {amount}")
    response = requests.post(bv.BETSLIP_URL, json=payload, headers=headers, cookies=get_cookies_with_auth())
    session.commit()

    if response.status_code != 200:
        logger.error(f"Failed to place bet: {response.status_code} - {response.text}")
        new_bet.status = "FAILED"
        session.commit()
        return new_bet

    new_bet.bet_id = _parse_bet_id_from_response(response)
    logger.info(f"Bet placed: {new_bet.bet_id}")
    session.commit()

    if wait_for_status_update:
        status, ref_id = get_bet_status_update(new_bet.bet_id)
        new_bet.status = status
        new_bet.ref_id = ref_id
    session.commit()

    logger.info(f"Bet placed: {new_bet}")
    return new_bet


def get_bet_status_update(bet_id: str, n_tries: int = 5) -> (str, str):
    """Get bet status update."""
    status, ref_id = _get_bet_status_update(bet_id)
    for _ in range(n_tries):
        if status in ["PENDING", "REQUEST_FAILED"]:
            time.sleep(1)
            status = _get_bet_status_update(bet_id)
            continue
        return status, ref_id
    return status, ref_id


def _get_bet_status_update(bet_id: str) -> (str, str):
    """Get bet status update."""
    headers = get_headers_with_auth()
    url = bv.BETSLIP_STATUS_URL.format(bet_id)
    response = requests.get(url, headers=headers, cookies=get_cookies_with_auth())
    if response.status_code != 200:
        logger.error(f"Failed to get bet status: {response.status_code} - {response.text}")
        return "REQUEST_FAILED", ""
    try:
        status = response.json().get("bets").get("bet")[0].get("response").get("status")
        betref = response.json().get("bets").get("bet")[0].get("betRef")
        return status, betref
    except Exception as e:
        logger.error(f"Failed to parse bet status: {e}. Response: {response.json()}")
        return "PARSE_FAILED", ""
