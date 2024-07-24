"""Transaction history."""
import datetime as dt
import time
from typing import Dict, Optional

import bs4
import requests

from sqlalchemy import and_
from src import global_config as conf
from src.book.everygame import logger
from src.book.everygame import core as eg
from src.db import get_session, Book, Bet

TXN_HISTORY_URL = "https://sports.everygame.eu/en/History/SportsBets?page={page_num}&loadPartial=true&from={start_date}&to={end_date}&pending=false&url=%2Fen%2FHistory%2FSportsBets"

_GRADED_STATUS_MAP = {
    "wonbet": "WIN",
    "lostbet": "LOSS",
    "refunded": "PUSH",
}


def _parse_soup(soup: bs4.BeautifulSoup) -> Dict[str, dict]:
    """Parse transaction response."""
    output = {}
    table = soup.find(class_="panel-body")
    if not table:
        table = soup
    rows = (
        table.find_all(class_="lostbet")
        + table.find_all(class_="wonbet")
        + table.find_all(class_="refunded")
    )
    for row in rows:
        href = row.find(class_="gm").get("href")
        ticket_number = href.split("/")[-1].split("?")[0]
        paid = float(row.find(class_="history-paid").text.strip())
        output[ticket_number] = {
            "ticket_number": ticket_number,
            "outcome": row["class"][0],
            "win_amount": paid,
        }
    return output


def _update_bets_from_txns(txns: dict, page_num: Optional[int] = None):
    update_count = 0
    with get_session() as session:
        book_id = Book.get_id_by_name(session, eg.SITE_NAME)
        bets_to_update = session.query(Bet).filter(
            and_(
                Bet.is_winner.is_(None),
                Bet.status.in_(["PENDING", "SUCCESS"]),
                Bet.book_id == book_id,
            )
        ).all()
        for bet in bets_to_update:
            txn = txns.get(bet.bet_id)
            if not txn:
                continue

            bet.is_winner = txn["outcome"] != "lostbet"
            bet.status = "SUCCESS"
            bet.graded_status = _GRADED_STATUS_MAP[txn["outcome"]]
            bet.win_amount = txn["win_amount"]
            update_count += 1
        session.commit()
    if page_num:
        logger.info(f"Page {page_num:2.0f}: {update_count} rows updated")
    else:
        logger.info(f"{update_count} rows updated")


async def update_bets_from_txns(n_pages: int = 3, account_id: int = conf.EveryGame.ACCOUNT_ID, **kwargs):
    if not conf.EveryGame.IS_ACTIVE:
        return
    start_date = (dt.datetime.utcnow() - dt.timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%S")
    end_date = dt.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%S")

    for i in range(1, n_pages+1):
        time.sleep(0.3)
        # logger.info(f"Getting transaction history page {i}")
        url = TXN_HISTORY_URL.format(
            page_num=i,
            start_date=start_date.replace(":", "%3A"),
            end_date=end_date.replace(":", "%3A"),
        )
        resp = requests.get(
            url,
            headers=eg.HEADERS,
            cookies=eg.get_cookies_with_auth(account_id),
            proxies=conf.EveryGame.PROXY.get_dict(conf.EveryGame.USE_BET_PROXY),
        )
        if not resp.ok:
            logger.error(f"Failed to get transaction history: {resp.status_code} - {resp.reason} - {resp.text[:200]}")
            continue
        _update_bets_from_txns(_parse_soup(bs4.BeautifulSoup(resp.text, "html.parser")), page_num=i)


if __name__ == "__main__":
    update_bets_from_txns(13)
