
import datetime as dt
import time
from typing import Optional, Dict

import grequests
import requests
from src.bovada import logger
from src.bovada import core as bv
from src.bovada.bet import get_bet_status_update
from src.db import get_session, Book, Bet


def __update_bets_from_txns(date_filter: Optional[str] = None):
    """Get bet status update."""
    if not date_filter:
        date_filter = (dt.datetime.utcnow() - dt.timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    url = bv.TRANSACTION_HISTORY_URL.format(token=bv.get_auth_token(), date_filter=date_filter, scroll="")
    resp = requests.get(url, headers=bv.get_headers_with_auth(), cookies=bv.get_cookies_with_auth())

    if resp.status_code == 401:
        logger.info(f"Auth token expired. Refreshing and retrying")
        bv.refresh_auth_token()
        resp = requests.get(url, headers=bv.get_headers_with_auth(), cookies=bv.get_cookies_with_auth())

    if not resp.ok:
        logger.error(f"Failed to get transaction history: {resp.status_code} - {resp.text}")
        return
    update_count = 0
    pending_count = 0
    txns = _parse_txn_response(resp.json())
    with get_session() as session:
        bets_to_update = session.query(Bet).filter(
            Bet.is_winner.is_(None),
            Bet.book_id == Book.get_id_by_name(session, bv.SITE_NAME),
            Bet.status.in_(["PENDING", "SUCCESS", "FAIL"]),
        ).all()
        for bet in bets_to_update:
            if bet.status == "PLACING":
                # Try to update the status
                status, ref_id, new_odds, fail_reason = get_bet_status_update(bet.bet_id)
                bet.status = status
                bet.fail_reason = fail_reason
                bet.ref_id = ref_id

            txn = txns.get(str(bet.ref_id))
            if not txn:
                # logger.info(f"Bet {bet.ref_id} not found in txns")
                # bet.status = "FAIL"
                pending_count += 1
                continue

            if txn["outcome"] in ["Win", "Loss"]:
                # logger.info(f"Updating bet {bet} with outcome {txn['outcome']}")
                bet.is_winner = txn["outcome"] == "Win"
                bet.graded_status = txn["outcome"].upper()
                bet.win_amount = txn["win_amount"]
                update_count += 1
        session.commit()
    logger.info(f"{update_count} rows updated")
    # logger.info(f"{pending_count} rows still pending.")


def update_bets_from_txns(n_pages: int = 3, update_all: bool = False):
    """Validate lines."""
    date_filter = (dt.datetime.utcnow() - dt.timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    with get_session() as session:
        book = Book.get_by_name(session, name=bv.SITE_NAME)
        bets = session.query(Bet).filter(
            Bet.book_id == book.id,
        ).all()
        txns = {}
        scroll_next = ""
        for i in range(n_pages):
            if update_all:
                txns = {}
            update_count = 0
            time.sleep(0.3)
            resp = requests.get(
                bv.TRANSACTION_HISTORY_URL.format(token=bv.get_auth_token(), date_filter=date_filter, scroll=scroll_next),
                headers=bv.get_headers_with_auth(),
                cookies=bv.get_cookies_with_auth(),
            )
            txns.update(_parse_txn_response(resp.json()))

            for bet in bets:
                txn = txns.get(str(bet.ref_id))
                if not txn:
                    # Likely still pending
                    continue
                if not update_all and bet.status == "SUCCESS" and bet.is_winner is not None:
                    continue
                if not txn["is_settled"]:
                    # Don't update anything until settled
                    continue
                if txn["outcome"] in ["No Action", "Push"]:
                    outcome = txn["outcome"]
                    if txn["outcome"] == "No Action":
                        outcome = "CANCELLED"
                    bet.is_winner = True
                    bet.graded_status = outcome.upper()
                    bet.win_amount = txn["win_amount"]
                    bet.status = "SUCCESS"
                    update_count += 1
                else:
                    bet.is_winner = txn["outcome"] == "Win"
                    bet.status = "SUCCESS"
                    bet.graded_status = txn["outcome"].upper()
                    bet.win_amount = txn["win_amount"]
                    update_count += 1
            logger.info(f"Page {i+1:2.0f}: {update_count} rows updated")
            session.commit()

            try:
                scroll_next = resp.json().get("scroll").get("next").replace("#", "%23")
            except:
                logger.info("No more pages")
                return


def _parse_txn_response(json_data: dict) -> Dict[str, dict]:
    """Parse transaction response."""
    output = {}
    # logger.debug(f"Got {len(json_data['items'])} txns")
    for row in json_data["items"]:
        refs = row["aggregate"].get("wallet", {}).get("references", [""])
        if not refs:
            continue
        ref_id = refs[0]
        outcome = row["aggregate"].get("sports")
        if not outcome:
            # Usually a deposit or withdrawal
            continue
        win_amount = row["aggregate"].get("wallet", {}).get("delta", {}).get("total", 0)
        win_loss = outcome.get("outcome")
        if not win_loss:
            continue
        output[str(ref_id)] = {
            "is_settled": outcome["txType"] == "Settled",
            "ref_id": ref_id,
            "risk": outcome["risk"],
            "win": outcome["win"],
            "win_amount": win_amount,
            "outcome": win_loss,
            "raw": outcome
        }
    return output


def validate(n_pages: int = 50):
    date_filter = (dt.datetime.utcnow() - dt.timedelta(days=16)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    with get_session() as session:
        book = Book.get_by_name(session, name=bv.SITE_NAME)
        bets = session.query(Bet).filter(
            Bet.book_id == book.id,
        ).all()
        all_bet_ids = [str(bet.ref_id) for bet in bets]
        txns = {}
        scroll_next = ""
        for i in range(n_pages):
            txns = {}
            time.sleep(0.3)
            resp = requests.get(
                bv.TRANSACTION_HISTORY_URL.format(
                    token=bv.get_auth_token(), date_filter=date_filter, scroll=scroll_next
                ),
                headers=bv.get_headers_with_auth(),
                cookies=bv.get_cookies_with_auth(),
            )
            txns.update(_parse_txn_response(resp.json()))
            logger.info(f"Page {i+1:2.0f}: {len(txns)} txns")

            # Check each txn id against all bets.
            for idx, txn in txns.items():
                if idx not in all_bet_ids:
                    logger.info(f"Txn {idx} not found in bets. {txn['raw']} - {txn['outcome']} - {txn['win_amount']}")

            try:
                scroll_next = resp.json().get("scroll").get("next").replace("#", "%23")
            except:
                logger.info("No more pages")
                return

if __name__ == "__main__":
    validate(40)
    # update_bets_from_txns(15)
    logger.info("Done!")
