"""Transaction history."""
import datetime as dt
from typing import Dict

import grequests
import requests

from sqlalchemy import and_

from src.bet.utils import red
from src.nitro import logger
from src.nitro import core as nb
from src.db import get_session, Book, Bet


def update_bets_from_txns(n_pages=1, date_filter: int = 7):
    """Get bet status update."""
    # if not bw.refresh_auth():
    #     logger.error(red("Failed to refresh auth"))
    #     return
    from_date = (dt.datetime.utcnow() - dt.timedelta(days=date_filter)).strftime("%Y-%m-%d")
    # Just add a day to now
    to_date = (dt.datetime.utcnow() + dt.timedelta(hours=24)).strftime("%Y-%m-%d")
    url = nb.TRANSACTION_HISTORY_URL.format(from_date=from_date, to_date=to_date)
    # Give a date like: Sun, 17 Mar 2024 20:16:10 GMT, 1 hour ago
    headers = {k: v for k, v in nb.HEADERS.items()}

    # TODO - pull this out to core
    req_session = requests.Session()
    for name, value in nb.get_cookies_with_auth().items():
        req_session.cookies.set_cookie(requests.cookies.create_cookie(name=name, value=str(value)))

    # # I have no idea why but calling this first seems to make the next request work
    # # It's probably setting some necessary headers or cookie
    # _ = req_session.get(nb.BALANCE_URL, json=nb.get_balance_payload(), headers=nb.HEADERS)
    # time.sleep(0.1)
    # headers["If-Modified-Since"] = (dt.datetime.utcnow() - dt.timedelta(hours=1)).strftime("%a, %d %b %Y %H:%M:%S GMT")
    resp = req_session.get(url, headers=headers)
    if resp.status_code != 200:
        logger.error(red(f"Failed to get transaction history: {resp.status_code} - {resp.reason} - {resp.text[:200]}"))
        return

    txns = _parse_txns(resp.json())
    # for idx, txn in txns.items():
    #     print(idx,txn)

    update_count = 0
    with get_session() as session:
        bets_to_update = session.query(Bet).filter(
            and_(
                Bet.is_winner.is_(None),
                # Bet.status.in_(["PENDING", "SUCCESS", "FAIL"]),
                Bet.book_id == Book.get_id_by_name(session, nb.SITE_NAME),
                Bet.bet_id.is_not(None),
            )
        ).all()
        for bet in bets_to_update:
            txn = txns.get(bet.bet_id)
            if not txn:
                # logger.info(f"Bet {bet.bet_id} not found in txns")
                continue

            bet.status = "SUCCESS"
            if txn["outcome"] in ["Win", "Lost"]:
                # logger.info(f"Updating bet {bet} with outcome {txn['outcome']}")
                bet.is_winner = txn["outcome"] == "Win"
                bet.graded_status = txn["outcome"].upper()
                bet.win_amount = txn["win_amount"]
                update_count += 1
            elif txn["outcome"] in ["Cancelled", "Push"]:
                logger.info(f"Updating bet {bet} with outcome {txn['outcome']}")
                bet.is_winner = True
                bet.graded_status = txn["outcome"].upper()
                bet.win_amount = txn["win_amount"]
                update_count += 1
            else:
                logger.info(f"Bet {bet.bet_id} has unknown outcome: {txn['outcome']}")
        session.commit()
    logger.info(f"Page  1: {update_count} rows updated")


def _parse_txns(txns: list) -> Dict[str, dict]:
    output = {}
    for txn in txns:
        # Each txn will have 1 item
        txn_id = str(txn["ID"])
        bet_row = txn["Items"][0]
        output[txn_id] = {
            "created_at": txn["PlacedDate"],
            "outcome": bet_row["Status"],
            "risked": txn["TotalStake"],
            "to_win": txn["TotalPossibleReturn"] - txn["TotalStake"],
            "win_amount": txn["TotalReturnedAmount"],
        }
    return output


if __name__ == "__main__":
    update_bets_from_txns()
