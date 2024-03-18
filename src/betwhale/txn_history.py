"""Transaction history."""
import datetime as dt
import time
from typing import Dict, Optional

import bs4
import grequests
import requests

from sqlalchemy import and_

from src.bet.utils import red
from src.betwhale import logger
from src.betwhale import core as bw
from src.db import get_session, Book, Bet


def update_bets_from_txns(n_pages=1, date_filter: int = 7):
    """Get bet status update."""
    # if not bw.refresh_auth():
    #     logger.error(red("Failed to refresh auth"))
    #     return
    from_date = (dt.datetime.utcnow() - dt.timedelta(days=date_filter)).strftime("%Y-%m-%d")
    # Just add a day to now
    to_date = (dt.datetime.utcnow() + dt.timedelta(hours=1)).strftime("%Y-%m-%d")
    url = bw.TRANSACTION_HISTORY_URL.format(from_date=from_date, to_date=to_date)
    # Give a date like: Sun, 17 Mar 2024 20:16:10 GMT, 1 hour ago
    headers = {k: v for k, v in bw.HEADERS.items()}

    # TODO - pull this out to core
    req_session = requests.Session()
    for name, value in bw.get_cookies_with_auth().items():
        req_session.cookies.set_cookie(requests.cookies.create_cookie(name=name, value=str(value)))

    # I have no idea why but calling this first seems to make the next request work
    # It's probably setting some necessary headers or cookie
    _ = req_session.get(bw.BALANCE_URL, json=bw.get_balance_payload(), headers=bw.HEADERS)
    time.sleep(0.1)
    headers["If-Modified-Since"] = (dt.datetime.utcnow() - dt.timedelta(hours=1)).strftime("%a, %d %b %Y %H:%M:%S GMT")
    resp = req_session.get(url, headers=headers)
    if resp.status_code != 200:
        logger.error(red(f"Failed to get transaction history: {resp.status_code} - {resp.reason} - {resp.text[:200]}"))
        return

    # print(resp.json())
    txns = _parse_txns(resp.json())
    # print(txns)

    update_count = 0
    with get_session() as session:
        bets_to_update = session.query(Bet).filter(
            and_(
                Bet.is_winner.is_(None),
                # Bet.status.in_(["PENDING", "SUCCESS", "FAIL"]),
                Bet.book_id == Book.get_id_by_name(session, bw.SITE_NAME),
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



"""
Response:
[
    {
        "ID": 35235842,
        "TotalStake": 0.20,
        "PlacedDate": "2024-03-17T01:58:50.8875886",
        "TotalPossibleReturn": 0.3835,
        "TotalReturnedAmount": 0.0000,
        "Items": [
            {
                "ID": 36988414,
                "Stake": 0.2000,
                "Status": "Lost",
                "Message": "Bet placed successfully. Ticket #: 35235842 Ticket Item #: 36988414 Stake: 0.2000",
                "TakenAmount": 0.20000000,
                "TotalOddValue": 1.9200,
                "PossibleReturn": 0.3835,
                "ReturnedAmount": 0.0000,
                "AccumulatorBonusAmount": null,
                "CashoutAmount": 0.0,
                "StatusCode": 3,
                "BalanceMode": "Normal",
                "Classification": 1,
                "IsInsured": false,
                "Selections": [
                    {
                        "ID": 53917271,
                        "Status": "Lost",
                        "SystemId": 20,
                        "OddValue": 1.92,
                        "MarketName": "Total Points",
                        "SystemHeaderID": 0,
                        "SportTypeName": "Basketball",
                        "HomePlayerName": null,
                        "AwayPlayerName": null,
                        "AdjustmentPoints": null,
                        "PitcherOption": 0,
                        "IsEarlyPayout": false,
                        "Event": {
                            "ID": 3342906,
                            "Name": "New York Knicks @ Sacramento Kings",
                            "CategoryName": "NBA",
                            "StartDate": "2024-03-17T02:10:00"
                        },
                        "Odd": {
                            "IsLive": false,
                            "Title": "Over",
                            "TitleSuffix": "217",
                            "OriginalTitle": "Over 217",
                            "SpecialBetValue": "217"
                        }
                    }
                ]
            }
        ]
    }
]
"""

