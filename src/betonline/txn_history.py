import dataclasses as dc
import datetime as dt
import time
from typing import Dict

import grequests
import requests
from sqlalchemy import and_
from src.betonline import logger
from src.betonline import core as bo
from src.db import get_session, Book, Bet


def _parse_txn_response(json_data: dict) -> Dict[str, dict]:
    """Parse transaction response."""
    output = {}
    if json_data is None or json_data.get("Data") is None:
        logger.error(f"Failed to parse txn response: {json_data}")
        return output
    for row in json_data["Data"]:
        ticket_number = str(row["TicketNumber"])
        output[ticket_number] = {
            "ticket_number": ticket_number,
            "risk": row["Risk"],
            "win": row["ToWin"],
            "outcome": row.get("WagerStatus", "Pending"),
        }
    return output


def update_bets_from_txns(date_filter: int = 7):
    """Get bet status update."""
    payload = bo.build_txn_payload(date_filter)
    resp = requests.post(
        bo.TRANSACTION_HISTORY_URL,
        json=payload,
        headers=bo.get_headers_with_auth(True),
    )

    if resp.status_code == 401:
        logger.info(f"Auth token expired. Refreshing and retrying")
        bo.refresh_auth_token()
        time.sleep(1)
        resp = requests.post(
            bo.TRANSACTION_HISTORY_URL,
            json=payload,
            headers=bo.get_headers_with_auth(add_current_time=True),
        )

    if not resp.ok:
        logger.error(f"Failed to get transaction history: {resp.status_code} - {resp.text} - {resp.reason}")
        return

    txns = _parse_txn_response(resp.json())
    update_count = 0
    with get_session() as session:
        bets_to_update = session.query(Bet).filter(
            and_(
                Bet.is_winner.is_(None),
                Bet.status.in_(["PENDING", "SUCCESS", "FAIL"]),
                Bet.book_id == Book.get_id_by_name(session, bo.SITE_NAME),
                Bet.bet_id.is_not(None),
            )
        ).all()
        for bet in bets_to_update:
            txn = txns.get(bet.bet_id)
            if not txn:
                logger.info(f"Bet {bet.bet_id} not found in txns")
                # bet.status = "MISSING"
                continue

            bet.status = "SUCCESS"
            if txn["outcome"] in ["Won", "Lost"]:
                # logger.info(f"Updating bet {bet} with outcome {txn['outcome']}")
                bet.is_winner = txn["outcome"] == "Won"
                update_count += 1
            elif txn["outcome"] in ["Cancelled", "Push"]:
                logger.info(f"Updating bet {bet} with outcome {txn['outcome']}")
                bet.to_win = 0
                bet.is_winner = True
                bet.status = "SUCCESS"
                update_count += 1
        session.commit()
    logger.info(f"{update_count} rows updated.")

