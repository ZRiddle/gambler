import time
from typing import Optional

import requests

from sqlalchemy.orm import Session

from src import odds
from src.db import Line, Bet, PodAlert, Book
from src.betonline import logger
from src.betonline.build_payload import build_payload
from src.betonline import core as bo


def place_bet(
    session: Session,
    line: Line,
    alert: PodAlert = None,
    amount: float = 1.0,
    **kwargs,
) -> Bet:
    """Place a bet.

    Args:
        session: DB session.
        line: Line to bet on.
        amount: Bet amount.
        alert: Alert associated with bet.
    """
    # First check if bet exists
    if Bet.get_by_line_id(session, line, include_outcome_id=True):
        logger.info(f"Bet already exists for line {line.id}")
        return
    # If positive odds, reduce bet amount so that the to_win amount = amount
    amount_win = odds.compute_bet_amount(amount, line.last_odds)
    if amount < 1 or amount_win < 1:
        logger.info(f"Bet amount too low: {amount} - {amount_win}")
        amount = max(1.0, odds.compute_bet_amount(1.0, line.last_odds))
    payload = build_payload(line, amount)
    headers = bo.get_headers_with_auth()
    book_id = Book.get_id_by_name(session, bo.SITE_NAME)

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
    resp = requests.post(bo.BETSLIP_URL, json=payload, headers=headers)
    session.commit()

    if resp.status_code == 401:
        logger.info(f"Auth token expired. Refreshing and retrying")
        bo.refresh_auth_token()
        time.sleep(1)
        headers = bo.get_headers_with_auth()
        resp = requests.post(bo.BETSLIP_URL, json=payload, headers=headers)

    if resp.status_code != 200:
        logger.error(f"Failed to place bet: {resp.status_code} - {resp.text}")
        new_bet.status = "FAIL"
        new_bet.fail_reason = f"{resp.status_code} - {resp.text}"
        session.commit()
        return new_bet

    resp_json = resp.json()
    if resp_json.get("errors"):
        new_bet.status = "FAIL"
        new_bet.fail_reason = resp_json.get("errors", [{}])[0].get("description")
        session.commit()
        logger.error(f"Possible failure to place bet: {resp_json.get('errors')[0]['description']}")
        return new_bet

    new_bet.bet_id = _parse_bet_id_from_response(resp)
    if not new_bet.bet_id:
        new_bet.status = "FAIL"
        new_bet.fail_reason = f"Failed to parse bet id from response: {resp.text}"
        logger.error(f"Failed to parse bet id from response: {resp.text}")
    else:
        new_bet.status = "SUCCESS"
    logger.info(f"Bet placed: {new_bet} - {new_bet.bet_id}")
    session.commit()

    return new_bet


def _parse_bet_id_from_response(response: requests.Response) -> str:
    """Parse bet id from response."""
    try:
        return response.json().get("ticketNumbers")[0]
    except Exception as e:
        logger.error(f"Failed to parse bet id: {e}. Response: {response.json()}")
        return ""
