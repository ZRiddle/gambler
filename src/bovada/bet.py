import time

import requests

from sqlalchemy.orm import Session

from src import odds
from src.db import Line, Bet, PodAlert, Book
from src.bovada import logger
from src.bovada.build_payload import build_payload
from src.bovada import core as bv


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
    alert: PodAlert = None,
    amount: float = 10.0,
    wait_for_status_update: bool = True,
    balance_amount: bool = False,
) -> Bet:
    """Place a bet.

    Args:
        session: DB session.
        line: Line to bet on.
        amount: Bet amount.
        alert: Alert associated with bet.
        wait_for_status_update: Wait for status update.
        balance_amount: If positive odds, reduce bet amount so that the to_win amount = amount.
    """
    # First check if bet exists
    if Bet.get_by_line_id(session, line.id):
        logger.info(f"Bet already exists for line {line.id}")
        return
    # If positive odds, reduce bet amount so that the to_win amount = amount
    if balance_amount and line.last_odds > 0:
        amount = odds.compute_bet_amount(amount, line.last_odds)
    if amount < 1:
        logger.info(f"Bet amount too low: {amount}")
        amount = 1.0
    response = requests.post(
        bv.BETSLIP_URL,
        json=build_payload(line, amount),
        headers=bv.get_headers_with_auth(),
        cookies=bv.get_cookies_with_auth(),
    )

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

    if response.status_code == 401:
        logger.info(f"Auth token expired. Refreshing and retrying")
        bv.refresh_auth_token()
        time.sleep(1)
        response = requests.post(
            bv.BETSLIP_URL,
            json=build_payload(line, amount),
            headers=bv.get_headers_with_auth(),
            cookies=bv.get_cookies_with_auth(),
        )

    if response.status_code != 200:
        logger.error(f"Failed to place bet: {response.status_code} - {response.text}")
        new_bet.status = "FAIL"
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


def get_bet_status_update(bet_id: str, n_tries: int = 3) -> (str, str):
    """Get bet status update."""
    status, ref_id = _get_bet_status_update(bet_id)
    for _ in range(n_tries):
        if status in ["PENDING", "REQUEST_FAILED"]:
            time.sleep(1)
            status, ref_id = _get_bet_status_update(bet_id)
            continue
        return status, ref_id
    return status, ref_id


def _get_bet_status_update(bet_id: str) -> (str, str):
    """Get bet status update."""
    headers = bv.get_headers_with_auth()
    url = bv.BETSLIP_STATUS_URL.format(bet_id)
    response = requests.get(url, headers=headers, cookies=bv.get_cookies_with_auth())
    if response.status_code == 401:
        logger.info(f"Auth token expired. Refreshing and retrying")
        bv.refresh_auth_token()
        headers = bv.get_headers_with_auth()
        response = requests.get(url, headers=headers, cookies=bv.get_cookies_with_auth())

    if response.status_code != 200:
        logger.error(f"Failed to get bet status for bet {bet_id}: {response.status_code} - {response.text}")
        return "REQUEST_FAILED", ""
    try:
        status = response.json().get("bets").get("bet")[0].get("response").get("status")
        betref = response.json().get("bets").get("bet")[0].get("betRef")
        if status == "FAIL":
            try:
                msg = response.json().get("bets").get("bet")[0].get("response").get("error")[0].get("message")
                args = response.json().get("bets").get("bet")[0].get("response").get("error")[0].get("args")
                args.pop("outcomeDescription")
                args.pop("eventDescription")
            except:
                msg = "Unknown"
                args = None

            logger.error(f"Failed to place bet: {msg} - {args}")
        return status, betref
    except Exception as e:
        logger.error(f"Failed to parse bet status: {e}. Response: {response.json()}")
        return "PARSE_FAILED", ""
