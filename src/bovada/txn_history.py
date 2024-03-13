
import datetime as dt
import time
from typing import Optional, Dict, List

import grequests
import requests

from src import utils, leagues, const
from src.bet.utils import yellow, green
from src.bovada import logger
from src.bovada import core as bv
from src.bovada.bet import get_bet_status_update
from src.db import get_session, Book, Bet


_PERIOD_MAP = {
    "First": "1H",
    "1st": "1H",
}

_MARKET_MAP = {
    "Win/Draw/Win": const.Market.MONEYLINE,
    "Head To Head": const.Market.MONEYLINE,

    'Handicap - Asian': const.Market.SPREAD,
    'Main Dynamic Asian Handicap': const.Market.SPREAD,
    'Main Dynamic Asian Goal Handicap': const.Market.SPREAD,
    'Handicap - Asian - Sets': const.Market.SET_SPREAD,

    'Main Dynamic Over/Under': const.Market.TOTAL,

    'Handicap - Asian Corners': const.Market.CORNERS_SPREAD,
}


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


def _update_bet_from_txn(bet: Bet, txn: dict):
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
                _update_bet_from_txn(bet, txn)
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
        selection = outcome.get("selections", [{}])[0]
        sport_name = selection.get("event", {}).get("path", "").split(" - ")[0]
        sport = leagues.Sport(sport_name.upper())
        # print(outcome)
        market_raw = selection.get("market", {}).get("description")
        if market_raw in _MARKET_MAP:
            market = _MARKET_MAP[market_raw]
        else:
            market = utils.clean_market(market_raw, sport)
        event_name = selection.get("event", {}).get("description", "")
        sep = " @ "
        if " vs " in event_name:
            sep = " vs "
        team1, team2 = event_name.split(sep)
        team1 = utils.clean_name(team1[1:].split("/*")[0].strip(), sport)
        team2 = utils.clean_name(team2[1:].split("/*")[0].strip(), sport)
        value = 0
        if market == const.Market.TOTAL:
            line_name, value = selection.get("description").replace("- 1H ", "").replace("- L1H ", "").split(" ", 1)
            line_name = utils.clean_name(line_name, sport)
            if "," in value:
                values = [float(x.strip().replace("{", "").replace("}", "")) for x in value.split(",")]
                value = sum(values) / len(values)
            else:
                value = float(value.replace("{", "").replace("}", ""))
        elif market == const.Market.SPREAD:
            line_name, value = selection.get("description").replace("- 1H ", "").replace("- L1H ", "").split("*/")
            line_name = utils.clean_name(line_name.split("/*")[0], sport)
            if "," in value:
                values = [float(x.strip()) for x in value.split(",")]
                value = sum(values) / len(values)
            else:
                value = float(value)
        elif market == const.Market.MONEYLINE:
            line_name = utils.clean_name(selection.get("description").replace("- 1H ", "").replace("- L1H ", "").split("/*")[0], sport)
        else:
            if "/*" in selection.get("description"):
                line_name = selection.get("description").replace("- 1H ", "").replace("- L1H ", "").split("/*")[0]
            else:
                line_name = utils.clean_name(selection.get("description").replace("- 1H ", "").replace("- L1H ", ""), sport)

        if selection.get("period") in _PERIOD_MAP:
            period = _PERIOD_MAP[selection.get("period")]
        else:
            period = utils.clean_period_name(selection.get("period"))
        output[str(ref_id)] = {
            "is_settled": outcome["txType"] == "Settled",
            "line_name": line_name,
            "market": market,
            "outcome": win_loss,
            "period": period,
            "price": int(selection.get("price")),
            "ref_id": ref_id,
            "risk": outcome["risk"],
            "sport": sport,
            "team1": team1,
            "team2": team2,
            "value": value,
            "win": outcome["win"],
            "win_amount": win_amount,
            #"raw": outcome
        }
    return output


def validate(n_pages: int = 50):
    date_filter = (dt.datetime.utcnow() - dt.timedelta(days=16)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    with get_session() as session:
        book = Book.get_by_name(session, name=bv.SITE_NAME)
        bets = session.query(Bet).filter(
            Bet.book_id == book.id,
        ).all()
        failed_bets = [bet for bet in bets if bet.status != "SUCCESS"]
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
                    logger.info(f"Txn {idx} not found in bets. {txn}")
                    match = search_for_failed_bet_match(txn, failed_bets)
                    if match:
                        # Update bet with info from txn
                        _update_bet_from_txn(match, txn)
                        session.commit()



            try:
                scroll_next = resp.json().get("scroll").get("next").replace("#", "%23")
            except:
                logger.info("No more pages")
                return


def search_for_failed_bet_match(txn: dict, failed_bets: List[Bet]) -> Optional[Bet]:
    """Search for a failed bet match."""
    for bet in failed_bets:
        if (
            bet.line.market == txn["market"]
            # and bet.line_name == txn["line_name"]
            and float(bet.line.value or 0) == txn["value"]
            and bet.bet_amount == txn["risk"]
            and bet.odds == txn["price"]
        ):
            if bet.line.name == txn["line_name"]:
                logger.info(green(f"Match found: {bet}"))
                return bet
            logger.info(yellow(f"Possible Match found: {bet} - some mismatch??"))
    return None


if __name__ == "__main__":
    validate(80)
    # update_bets_from_txns(15)
    logger.info("Done!")
