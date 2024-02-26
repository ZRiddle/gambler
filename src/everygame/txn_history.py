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


TXN_HISTORY_URL = "https://sports.everygame.eu/en/History/SportsBets?page={page_num}&loadPartial=true&from={start_date}&to={end_date}&url=%2Fen%2FHistory%2FSportsBets"


def _parse_soup(soup: bs4.BeautifulSoup) -> Dict[str, dict]:
    """Parse transaction response."""
    output = {}
    table = soup.find(class_="panel-body")
    if not table:
        table = soup
    rows = table.find_all(class_="lostbet") + table.find_all(class_="wonbet")
    for row in rows:
        href = row.find(class_="gm").get("href")
        ticket_number = href.split("/")[-1].split("?")[0]
        paid = float(row.find(class_="history-paid").text.strip())
        output[ticket_number] = {
            "ticket_number": ticket_number,
            "is_winner": row["class"][0] == "wonbet",
            "win_amount": paid,
        }
    return output


def __update_bets_from_txns(**kwargs):
    """Get bet status update."""
    resp = requests.post(eg.TXN_HISTORY_URL, headers=eg.HEADERS, cookies=eg.get_cookies_with_auth())

    if not resp.ok:
        logger.error(f"Failed to get transaction history: {resp.status_code} - {resp.text} - {resp.reason}")
        return

    soup = bs4.BeautifulSoup(resp.text, "html.parser")
    txns = _parse_soup(soup)
    return _update_bets_from_txns(txns)


def _update_bets_from_txns(txns: dict):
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
            bet.graded_status = "WIN" if txn["is_winner"] else "LOSS"
            bet.win_amount = txn["win_amount"]
            update_count += 1
        session.commit()
    logger.info(f"{update_count} rows updated")


def update_bets_from_txns(n_pages: int = 3, **kwargs):
    start_date = (dt.datetime.utcnow() - dt.timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%S")
    end_date = dt.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%S")

    for i in range(1, n_pages):
        time.sleep(0.3)
        # logger.info(f"Getting transaction history page {i}")
        url = TXN_HISTORY_URL.format(
            page_num=i,
            start_date=start_date.replace(":", "%3A"),
            end_date=end_date.replace(":", "%3A"),
        )
        resp = requests.get(url, headers=eg.HEADERS, cookies=eg.get_cookies_with_auth())
        if not resp.ok:
            logger.error(f"Failed to get transaction history: {resp.status_code} - {resp.text} - {resp.reason}")
            continue
        _update_bets_from_txns(_parse_soup(bs4.BeautifulSoup(resp.text, "html.parser")))


if __name__ == "__main__":
    update_bets_from_txns(12)