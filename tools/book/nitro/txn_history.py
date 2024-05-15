"""Transaction history."""
import datetime as dt
from typing import Dict

from sqlalchemy import and_

from tools import global_config as conf
from tools.bet.utils import red
from tools.book.nitro import logger
from tools.book.nitro import core as nb
from tools.db import get_session, Book, Bet


def update_bets_from_txns(n_pages=1, date_filter: int = 7):
    """Get bet status update."""
    if not conf.Nitro.IS_ACTIVE:
        return
    # if not bw.refresh_auth():
    #     logger.error(red("Failed to refresh auth"))
    #     return
    from_date = (dt.datetime.utcnow() - dt.timedelta(days=date_filter)).strftime("%Y-%m-%d")
    # Just add a day to now
    to_date = (dt.datetime.utcnow() + dt.timedelta(hours=24)).strftime("%Y-%m-%d")
    url = nb.TRANSACTION_HISTORY_URL.format(from_date=from_date, to_date=to_date)
    scraper = nb.get_scraper(auth=True)
    scraper.headers["If-Modified-Since"] = (dt.datetime.utcnow() - dt.timedelta(hours=1)).strftime(
        "%a, %d %b %Y %H:%M:%S GMT"
    )
    resp = scraper.get(url)
    if resp.status_code != 200:
        logger.error(red(f"Failed to get transaction history: {resp.status_code} - {resp.reason} - {resp.text[:200]}"))
        return

    txns = _parse_txns(resp.json())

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
            if txn["outcome"] in ["Win", "Lost", "HalfWin"]:
                graded_status = "LOSS" if txn["outcome"] == "Lost" else "WIN"
                # logger.info(f"Updating bet {bet} with outcome {txn['outcome']}")
                bet.is_winner = txn["outcome"] == "Lost"
                bet.graded_status = graded_status
                bet.win_amount = txn["win_amount"]
                update_count += 1
            elif txn["outcome"] in ["Cancelled", "Push", "Refund", "HalfLose"]:
                logger.info(f"Updating bet {bet} with outcome {txn['outcome']}")
                bet.is_winner = True
                bet.graded_status = "PUSH"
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
