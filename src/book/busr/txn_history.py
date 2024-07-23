
import datetime as dt
import time
from typing import Optional, Dict, List

import grequests
import requests

from src import utils, leagues, const
from src import global_config as conf
from src.bet.utils import yellow, green
from src.book.busr import logger
from src.book.busr import core as bv
from src.db import get_session, Book, Bet


def _update_bet_from_txn(bet: Bet, txn: dict) -> Bet:
    """Update bet from txn."""
    if txn["outcome"] in ["No Action", "Push"]:
        outcome = txn["outcome"]
        if txn["outcome"] == "No Action":
            outcome = "CANCELLED"
        bet.is_winner = True
        bet.graded_status = outcome.upper()
        bet.win_amount = txn["win_amount"]
        bet.status = "SUCCESS"
    else:
        bet.is_winner = txn["outcome"] == "Win"
        bet.status = "SUCCESS"
        bet.graded_status = txn["outcome"].upper()
        bet.win_amount = txn["win_amount"]
    return bet


def update_bets_from_txns(n_pages: int = 3, update_all: bool = False):
    """Validate lines."""
    if not conf.BUSR.IS_ACTIVE or not conf.BUSR.IS_BETTING_ACTIVE:
        return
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
            scraper = bv.get_scraper(auth=True)
            resp = requests.get(
                bv.TRANSACTION_HISTORY_URL.format(token=bv.get_auth_token(), date_filter=date_filter, scroll=scroll_next),
                headers=bv.get_headers_with_auth(base_headers=scraper.headers),
                proxies=conf.BUSR.PROXY.get_dict(conf.BUSR.USE_BET_PROXY),
                verify=False,
            )
            closed_txns, open_txns = _parse_txn_response(resp.json())
            txns.update(closed_txns)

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
                _update_bet_from_txn(bet, txn)
                update_count += 1
            logger.info(f"Page {i+1:2.0f}: {update_count} rows updated")
            session.commit()

            try:
                scroll_next = resp.json().get("scroll").get("next").replace("#", "%23")
            except:
                logger.info("No more pages")
                return


def _parse_txn_response(resp_json: dict) -> Dict[str, dict]:
    return resp_json


if __name__ == "__main__":
    update_bets_from_txns(15)
    logger.info("Done!")
