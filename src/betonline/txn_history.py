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
    for row in json_data["Data"]:
        ticket_number = row["TicketNumber"]
        if row["WagerStatus"] == "Pending":
            # Only add settled bets
            continue

        output[str(ticket_number)] = {
            "ticket_numbner": str(ticket_number),
            "risk": row["Risk"],
            "win": row["ToWin"],
            "outcome": row.get("WagerStatus", "Pending"),
        }
    return output


def update_bets_from_txns(date_filter: int = 7):
    """Get bet status update."""
    payload = _build_paylod(date_filter)
    resp = requests.post(
        bo.TRANSACTION_HISTORY_URL,
        json=payload,
        headers=bo.get_headers_with_auth(),
    )

    if resp.status_code == 401:
        logger.info(f"Auth token expired. Refreshing and retrying")
        bo.refresh_auth_token()
        time.sleep(1)
        resp = requests.post(
            bo.TRANSACTION_HISTORY_URL,
            json=payload,
            headers=bo.get_headers_with_auth(),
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
                Bet.status.in_(["PENDING", "SUCCESS"]),
                Bet.book_id == Book.get_id_by_name(session, bo.SITE_NAME),
            )
        ).all()
        for bet in bets_to_update:
            txn = txns.get(bet.bet_id)
            if not txn:
                continue

            if txn["outcome"] in ["Won", "Lost"]:
                logger.info(f"Updating bet {bet} with outcome {txn['outcome']}")
                bet.is_winner = txn["outcome"] == "Won"
                bet.status = "SUCCESS"
                update_count += 1
        session.commit()
    logger.info(f"{update_count} rows updated.")


def _build_paylod(date_filter: int = 7) -> dict:
    """Build payload."""
    now = dt.datetime.now()
    start_date = now - dt.timedelta(days=date_filter)
    return {
        "Id": None,
        "EndDate": now.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        "StartDate": start_date.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        "Status": None,
        "Product": None,
        "WagerType": None,
        "FreePlayFlag": None,
        "StartPosition": 0,
        "TotalPerPage": 100,
        "IsDailyFigureReport": False,
    }
