import asyncio
import datetime as dt
import time
from typing import Optional, Dict, List

import grequests
import requests

from src import utils, leagues, const
from src import global_config as conf
from src.bet.utils import yellow, green
from src.book.bovada import logger
from src.book.bovada import core as bv
from src.db import get_session, Book, Bet

_ALLOW_PARTIAL_MATCH = False
_ADD_MISSING_BETS = False  # Add missing bets to db
_DATE_FMT = "%Y-%m-%dT%H:%M:%S.%fZ"
_DATE_FMT2 = "%Y-%m-%dT%H:%M:%SZ"

SPECIALS_AND_PARLAYS = [
    "24031914768584",
]

_PERIOD_MAP = {
    "First": "1H",
    "1st": "1H",
}

_MARKET_MAP = {
    "Win/Draw/Win": const.Market.MONEYLINE,
    "Head To Head": const.Market.MONEYLINE,
    "Win Match - Draw No Bet": const.Market.DRAW_NO_BET,

    'Handicap - Asian': const.Market.SPREAD,
    'Handicap - Asian - Games': const.Market.SPREAD,
    'Main Dynamic Asian Handicap': const.Market.SPREAD,
    'Main Dynamic Asian Goal Handicap': const.Market.SPREAD,
    'Handicap - Asian - Sets': const.Market.SET_SPREAD,
    "Main Dynamic Asian Runline": const.Market.SPREAD,

    'Main Dynamic Over/Under': const.Market.TOTAL,

    'Handicap - Asian Corners': const.Market.CORNERS_SPREAD,
}

_IGNORE_BET_IDS = [  # Wales game...
    "24031914791258", "24031914790292", "24031914791297", "24031915313921",
    "24031914810462", "24031914790456", "24031915249488", "24031921171791",
    "24041925324214", "24041925195899", "24031920552996", "24041933070334",
    "24041925205562", "24041927907470", "24041927907443", "24041927907277",
    "24041927907605", "24041927907564", "24041927898475", "24041927907257",
    "24041927907535", "24041931681611", "24041931682490", "24041931090548",
    "24041933124149", "24041933135854", "24041933135214", "24041933531962",
    "24041933532068", "24051937336468", "24051937332336", "24051937331714",
    "24051937335708", "24051937332205", "24051937346609", "24051937346963",
    "24051937701398", "24051937701780", "24051937701936", "24051937845820",
    "24051937846678", "24051948853974", "24051948778901", "24051948854023",
    "123",
]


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


async def update_bets_from_txns(n_pages: int = 3, update_all: bool = False, account_id: int = conf.Bovada.ACCOUNT_ID):
    """Validate lines."""
    if not conf.Bovada.IS_ACTIVE or not conf.Bovada.IS_BETTING_ACTIVE:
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
            scraper = bv.get_scraper(auth=True, account_id=account_id)
            resp = requests.get(
                bv.TRANSACTION_HISTORY_URL.format(
                    token=bv.get_auth_token(account_id=account_id),
                    date_filter=date_filter,
                    scroll=scroll_next,
                ),
                headers=bv.get_headers_with_auth(base_headers=scraper.headers, account_id=account_id),
                proxies=conf.Bovada.PROXY.get_dict(conf.Bovada.USE_BET_PROXY),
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


def _parse_txn_response(json_data: dict) -> tuple[Dict[str, dict], Dict[str, dict]]:
    """Parse transaction response."""
    output = {}
    open_bets = {}
    # logger.debug(f"Got {len(json_data['items'])} txns")
    if not json_data.get("items"):
        return output, open_bets
    for row in json_data["items"]:
        refs = row["aggregate"].get("wallet", {}).get("references", [""])
        if not refs:
            continue
        ref_id = refs[0]
        if ref_id in SPECIALS_AND_PARLAYS:
            continue
        outcome = row["aggregate"].get("sports")
        try:
            created_at = dt.datetime.strptime(row.get("productGroupTimestamp"), _DATE_FMT)
        except:
            created_at = dt.datetime.strptime(row.get("productGroupTimestamp"), _DATE_FMT2)
        if not outcome:
            # Usually a deposit or withdrawal
            continue
        win_amount = row["aggregate"].get("wallet", {}).get("delta", {}).get("total", 0)
        win_loss = outcome.get("outcome")
        if not win_loss:
            continue
        selection = outcome.get("selections", [{}])[0]
        sport_name = selection.get("event", {}).get("path", "").split(" - ")[0]
        if sport_name.lower() in ["specials"]:
            continue
        if sport_name == "UFC/MMA":
            sport_name = "MMA"
        sport = leagues.Sport.get_sport(sport_name)
        market_raw = selection.get("market", {}).get("description")
        if market_raw in _MARKET_MAP:
            market = _MARKET_MAP[market_raw]
        else:
            market = market_raw.replace("}", "").replace("{", "").split("/*")[0]
            market = utils.clean_market(market, sport)
        event_name = selection.get("event", {}).get("description", "")
        sep = " @ "
        if " vs " in event_name:
            sep = " vs "
        if sep not in event_name:
            logger.info(f"Bad event: {event_name}")
            continue
        team1, team2 = event_name.split(sep)
        team1 = utils.clean_name(team1[1:].split("/*")[0].strip(), sport)
        team2 = utils.clean_name(team2[1:].split("/*")[0].strip(), sport)
        value = 0
        if market in [const.Market.TOTAL, const.Market.CORNERS_TOTAL] or "Total" in market:
            line_name, value = selection.get("description").replace("- 1H ", "").replace("- L1H ", "").split(" ", 1)
            line_name = utils.clean_name(line_name, sport)
            if "," in value:
                values = [float(x.strip().replace("{", "").replace("}", "")) for x in value.split(",")]
                value = sum(values) / len(values)
            else:
                value = float(
                    value
                    .replace("{", "")
                    .replace("}", "")
                    .replace("- S1", "")
                    .replace("- Q1", "")
                    .replace("- Q2", "")
                    .replace("- Q3", "")
                    .replace("- Q4", "")
                    .replace("- 1I ", "")
                    .replace("- LQ1", "")
                    .replace("- LQ2", "")
                    .replace("- LQ3", "")
                    .replace("- LQ4", "")
                    .strip()
                )
        elif market in [const.Market.SPREAD, const.Market.CORNERS_SPREAD] or "Spread" in market:
            if "/*" in selection.get("description"):
                line_name, value = selection.get("description").replace("- 1H ", "").replace("- L1H ", "").split("*/")
                line_name = utils.clean_name(line_name.split("/*")[0], sport)
            else:
                # Split on last space: 'Los Angeles Lakers -7.0'
                line_name, value = selection.get("description").replace("- 1H ", "").replace("- L1H ", "").rsplit(" ", 1)
                line_name = utils.clean_name(line_name, sport)
            if "," in value:
                values = [float(x.strip()) for x in value.split(",")]
                value = sum(values) / len(values)
            else:
                value = float(
                    value
                    .replace("{", "")
                    .replace("}", "")
                    .replace("- S1", "")
                    .replace("- Q1", "")
                    .replace("- Q2", "")
                    .replace("- Q3", "")
                    .replace("- Q4", "")
                    .strip()
                )
        elif market == const.Market.MONEYLINE:
            line_name = utils.clean_name(selection.get("description").replace("- 1H ", "").replace("- L1H ", "").split("/*")[0], sport)
        else:
            if "/*" in selection.get("description"):
                line_name = utils.clean_name(
                    selection.get("description").replace("- 1H ", "").replace("- L1H ", "").split("/*")[0], sport
                )
            else:
                line_name = utils.clean_name(
                    selection.get("description").replace("- 1H ", "").replace("- L1H ", ""), sport
                )

        if selection.get("period") in _PERIOD_MAP:
            period = _PERIOD_MAP[selection.get("period")]
        else:
            period = utils.clean_period_name(selection.get("period"))
        new_row = {
            "created_at": created_at,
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
        if win_loss:
            output[str(ref_id)] = new_row
        else:
            open_bets[str(ref_id)] = new_row
    return output, open_bets


async def validate(n_pages: int = 50, verbose: bool = True, account_id: int = conf.Bovada.ACCOUNT_ID):
    date_filter = (dt.datetime.utcnow() - dt.timedelta(days=16)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    with get_session() as session:
        book = Book.get_by_name(session, name=bv.SITE_NAME)
        bets = session.query(Bet).filter(
            Bet.book_id == book.id,
        ).all()
        failed_bets = [bet for bet in bets if bet.status != "SUCCESS" or bet.ref_id in ["bet1", "", None]]
        all_bet_ids = [str(bet.ref_id) for bet in bets]
        txns = {}
        scroll_next = ""
        for i in range(n_pages):
            txns = {}
            time.sleep(0.3)
            resp = requests.get(
                bv.TRANSACTION_HISTORY_URL.format(
                    token=bv.get_auth_token(account_id=account_id), date_filter=date_filter, scroll=scroll_next
                ),
                headers=bv.get_headers_with_auth(account_id=account_id),
                cookies=bv.get_cookies_with_auth(account_id=account_id),
                proxies=conf.Bovada.PROXY.get_dict(conf.Bovada.USE_BET_PROXY),
                verify=False,
            )
            if resp.status_code != 200:
                logger.error(f"Failed to get txns: {resp.status_code} - {resp.text}")
                return
            closed_txns, open_txns = _parse_txn_response(resp.json())
            txns.update(closed_txns)
            if verbose:
                logger.info(f"Page {i+1:2.0f}: {len(txns)} txns")

            # Check each txn id against all bets.
            for idx, txn in txns.items():
                if idx not in all_bet_ids:
                    if idx in _IGNORE_BET_IDS:
                        continue
                    #logger.info(f"Txn {idx} not found in bets")#. {txn}")
                    match = search_for_failed_bet_match(txn, failed_bets)
                    if match:
                        # Update bet with info from txn
                        match.ref_id = idx
                        _update_bet_from_txn(match, txn)
                        session.commit()
                    elif _ADD_MISSING_BETS:
                        logger.info(f"Adding missing bet to db: {idx}")
                        new_bet = Bet(
                            book_id=book.id,
                            created_at=txn["created_at"],
                            event_id=0,
                            line_id=0,
                            alert_id=-1,  # 0 is for arb
                            bet_amount=txn["risk"],
                            to_win=txn["win"],
                            odds=txn["price"],
                            ref_id=idx,
                        )
                        new_bet = _update_bet_from_txn(new_bet, txn)
                        session.add(new_bet)
                        session.commit()
                        session.refresh(new_bet)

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
            and abs(bet.bet_amount - txn["risk"]) <= 0.02
            and int(bet.odds) == int(txn["price"])
        ):
            if bet.line.name == txn["line_name"] and float(bet.line.value or 0) == float(txn["value"]):
                logger.info(green(f"Match found: {bet}"))
                return bet

            if txn["line_name"] in bet.line.name:
                logger.info(yellow(f"Possible Match found: {bet} - some mismatch?? {bet.line.value} = {txn['value']}?"))
                if _ALLOW_PARTIAL_MATCH:
                    logger.info(
                        green(f"Allowing partial match: {bet}")
                    )
                    return bet
    return None


if __name__ == "__main__":
    asyncio.get_event_loop().run_until_complete(validate(20))
    # update_bets_from_txns(15)
    logger.info("Done!")
