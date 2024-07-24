import time
from typing import Dict

from sqlalchemy import and_
from src import global_config as conf
from src.book.betonline import logger
from src.book.betonline import core as bo
from src.db import get_session, Book, Bet


def _parse_txn_response(json_data: dict) -> Dict[str, dict]:
    """Parse transaction response."""
    output = {}
    if json_data is None or json_data.get("Data") is None:
        logger.error(f"Failed to parse txn response: {json_data}")
        return output
    for row in json_data["Data"]:
        ticket_number = str(row["TicketNumber"])
        outcome = row.get("WagerStatus", "Pending")
        if outcome == "Won":
            outcome = "WIN"
        elif outcome == "Lost":
            outcome = "LOSS"
        else:
            outcome = outcome.upper()
        output[ticket_number] = {
            "ticket_number": ticket_number,
            "risk": row["Risk"],
            "win": row["ToWin"],
            "win_amount": row.get("ToReturn") or 0.0,
            "outcome": outcome,
        }
    return output


async def update_bets_from_txns(n_pages=2, date_filter: int = 7, account_id: int = conf.BetOnline.ACCOUNT_ID):
    """Get bet status update."""
    if not conf.BetOnline.IS_ACTIVE:
        return
    for page_num in range(n_pages):
        await _update_bets_from_txn_page(page_num, date_filter)
        time.sleep(1)


async def _update_bets_from_txn_page(page_num: int, date_filter: int = 7, account_id: int = conf.BetOnline.ACCOUNT_ID):
    payload = bo.build_txn_payload(date_filter, page_num=page_num)
    scraper = bo.get_scraper(auth=True, add_time=True, account_id=account_id)
    resp = scraper.post(
        bo.TRANSACTION_HISTORY_URL,
        json=payload,
        proxies=conf.BetOnline.PROXY.get_dict(conf.BetOnline.USE_BET_PROXY),
    )

    if resp.status_code == 401:
        logger.info(f"Auth token expired. Refreshing and retrying")
        await bo.refresh_auth_token(account_id=account_id)
        time.sleep(1)
        # Get new scraper with updated auth token
        scraper = bo.get_scraper(auth=True, add_time=True, account_id=account_id)
        resp = scraper.post(
            bo.TRANSACTION_HISTORY_URL,
            json=payload,
            proxies=conf.BetOnline.PROXY.get_dict(conf.BetOnline.USE_BET_PROXY),
        )

    if not resp.ok:
        logger.error(f"Failed to get transaction history: {resp.status_code} - {resp.reason} - {resp.text[:200]}")
        return

    txns = _parse_txn_response(resp.json())
    update_count = 0
    with get_session() as session:
        bets_to_update = session.query(Bet).filter(
            and_(
                Bet.is_winner.is_(None),
                # Bet.status.in_(["PENDING", "SUCCESS", "FAIL"]),
                Bet.book_id == Book.get_id_by_name(session, bo.SITE_NAME),
                Bet.bet_id.is_not(None),
            )
        ).all()
        for bet in bets_to_update:
            txn = txns.get(bet.bet_id)
            if not txn:
                if page_num == 0:
                    logger.info(f"Bet {bet.bet_id} not found in txns")
                # bet.status = "MISSING"
                continue

            bet.status = "SUCCESS"
            if txn["outcome"] in ["WIN", "LOSS"]:
                # logger.info(f"Updating bet {bet} with outcome {txn['outcome']}")
                bet.is_winner = txn["outcome"] == "WIN"
                bet.graded_status = txn["outcome"]
                bet.win_amount = txn["win_amount"]
                update_count += 1
            elif txn["outcome"] in ["CANCELLED", "PUSH"]:
                logger.info(f"Updating bet {bet} with outcome {txn['outcome']}")
                bet.is_winner = True
                bet.graded_status = "PUSH"
                bet.win_amount = txn["win_amount"]
                bet.status = "SUCCESS"
                update_count += 1
        session.commit()
    logger.info(f"Page  1: {update_count} rows updated")

