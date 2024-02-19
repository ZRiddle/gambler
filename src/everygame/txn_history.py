"""Transaction history."""
import datetime as dt
import time
from typing import Dict

import bs4
import grequests
import requests

from sqlalchemy import and_
from src.everygame import logger
from src.everygame import core as eg
from src.db import get_session, Book, Bet


def _parse_soup(soup: bs4.BeautifulSoup) -> Dict[str, dict]:
    """Parse transaction response."""
    output = {}
    table = soup.find(class_="panel-body")
    rows = table.find_all(class_="lostbet") + table.find_all(class_="wonbet")
    for row in rows:
        href = row.find(class_="gm").get("href")
        ticket_number = href.split("/")[-1].split("?")[0]
        output[ticket_number] = {
            "ticket_number": ticket_number,
            "is_winner": row["class"][0] == "wonbet",
        }
    return output


def update_bets_from_txns(date_filter: int = 7):
    """Get bet status update."""
    del date_filter
    resp = requests.post(eg.TXN_HISTORY_URL, headers=eg.HEADERS, cookies=eg.get_cookies_with_auth())

    if not resp.ok:
        logger.error(f"Failed to get transaction history: {resp.status_code} - {resp.text} - {resp.reason}")
        return

    soup = bs4.BeautifulSoup(resp.text, "html.parser")
    txns = _parse_soup(soup)
    update_count = 0
    with get_session() as session:
        bets_to_update = session.query(Bet).filter(
            and_(
                Bet.is_winner.is_(None),
                Bet.status.in_(["PENDING", "SUCCESS"]),
                Bet.book_id == Book.get_id_by_name(session, eg.SITE_NAME),
            )
        ).all()
        for bet in bets_to_update:
            txn = txns.get(bet.bet_id)
            if not txn:
                continue

            bet.is_winner = txn["is_winner"]
            bet.status = "SUCCESS"
            update_count += 1
        session.commit()
    logger.info(f"{update_count} rows updated.")
