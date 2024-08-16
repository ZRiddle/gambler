import json
import time
from typing import Optional, Dict

import requests
import xmltodict

from sqlalchemy.orm import Session

from src import global_config as conf
from src.bet.utils import red, cyan, yellow
from src.utils import odds
from src.db import Line, Bet, PodAlert, Book
from src.book.bovada import logger
from src.book.bovada.build_payload import build_payload
from src.book.bovada import core as bv
from src.utils.amounts import round_amount

_RETRY_ON_ODDS_UPDATE = True
_LAST_BET_TIME: Dict[int, float] = {}
MAX_PERC = 1.0
MIN_AMOUNT_TO_BET = 10.0


async def place_bet(
    session: Session,
    line: Line,
    alert: PodAlert = None,
    amount: float = 1.0,
    wait_for_status_update: bool = True,
    min_odds: Optional[int] = None,
    force: bool = False,
    account_id: int = conf.Bovada.ACCOUNT_ID,
    **kwargs,
) -> Optional[Bet]:
    """Place a bet.

    Args:
        session: DB session.
        line: Line to bet on.
        amount: Bet amount.
        alert: Alert associated with bet.
        wait_for_status_update: Wait for status update.
        min_odds: min odds change to still bet.
        force: Force bet placement and ignore existing bets.
        account_id: Account ID to use.
    """
    global _LAST_BET_TIME
    last_bet_time = _LAST_BET_TIME.get(account_id, 0)
    if not conf.Bovada.IS_BETTING_ACTIVE:
        logger.info("Bovada bet is not active. Skipping.")
        return
    # First check if bet exists
    if not force and Bet.get_by_line_id(session, line, include_outcome_id=True, account_id=account_id):
        logger.info(f"Bet already exists for line {line.id}")
        return
    if time.time() - last_bet_time < conf.Bovada.BET_TIMEOUT:
        logger.info(
            f"Another bet was placed too recently {time.time() - last_bet_time:.1f}s/{conf.Bovada.BET_TIMEOUT}s"
        )
        return
    # Get most recent info on line
    new_price, new_price_id = get_new_price_and_price_id(line.outcome_id)
    if new_price != line.last_odds:
        logger.info(yellow(f"Odds changed from {line.last_odds} --> {new_price}."))
        line.last_odds = new_price
        line.price_id = new_price_id
        if new_price < min_odds:
            logger.info(yellow(f"Odds too low: {new_price} < {min_odds}. Skipping."))
            return
    # Add line to session
    session.add(line)
    session.commit()
    session.refresh(line)
    scraper = bv.get_scraper(auth=True, account_id=account_id)
    if amount < 0.50:
        logger.info(f"Bet amount too low: {amount}")
        amount = 0.50
    max_amount, line_max_bet = await get_max_bet_amount(line, scraper, account_id=account_id)

    # logger.info(f"Max bet amount: ${max_amount}")
    if amount > max_amount:
        logger.info(f"Bet amount (${amount}) too high. Betting max: ${max_amount}")
        amount = max_amount
    else:
        old_amount = amount
        amount = round_amount(amount)
        logger.info(f"Rounded bet amount from ${old_amount} -> ${amount}")
    if amount < MIN_AMOUNT_TO_BET:
        return
    scraper.headers["Content-Type"] = "application/json"
    response = requests.post(
        bv.BETSLIP_URL,
        headers=bv.get_headers_with_auth(base_headers=scraper.headers, account_id=account_id),
        json=build_payload(line, amount),
        proxies=conf.Bovada.PROXY.get_dict(conf.Bovada.USE_BET_PROXY),
        verify=False,
    )
    _LAST_BET_TIME[account_id] = time.time()

    book_id = Book.get_id_by_name(session, bv.SITE_NAME)
    new_bet = Bet(
        book_id=book_id,
        event_id=line.event_id,
        line_id=line.id,
        alert_id=alert.id if alert else 0,
        bet_amount=amount,
        to_win=odds.compute_win_amount(amount, line.last_odds),
        odds=line.last_odds,
        account_id=account_id,
        max_bet=line_max_bet,
    )

    session.add(new_bet)
    session.commit()
    session.refresh(new_bet)
    logger.info(f"Placing bet {new_bet} with amount {amount}")

    # if response.status_code == 401:
    #     logger.info(f"Auth token expired. Refreshing and retrying")
    #     time.sleep(0.2)
    #     scraper = bv.get_scraper(auth=True, account_id=account_id)
    #     scraper.headers["Content-Type"] = "application/json"
    #     response = requests.post(
    #         bv.BETSLIP_URL,
    #         headers=bv.get_headers_with_auth(base_headers=scraper.headers),
    #         json=build_payload(line, amount),
    #         proxies=conf.Bovada.PROXY.get_dict(conf.Bovada.USE_BET_PROXY),
    #         verify=False
    #     )

    if response.status_code != 200:
        logger.error(red(f"Failed to place bet: {response.status_code} - {response.text}"))
        new_bet.status = "FAIL"
        new_bet.fail_reason = f"{response.status_code} - {response.text}"
        session.commit()
        _LAST_BET_TIME[account_id] = _LAST_BET_TIME.get(account_id, 0) - 10
        return new_bet

    bet_id = _parse_bet_id_from_response(response)
    new_bet.bet_id = bet_id
    logger.info(f"Bet placed: {new_bet.bet_id}")
    session.commit()
    if isinstance(bet_id, int):
        new_bet.ref_id = bet_id
        new_bet.status = "SUCCESS"
        logger.info(cyan(f"Bet placed: {new_bet}"))
        return new_bet

    if wait_for_status_update:
        status, ref_id, new_odds, fail_reason = get_bet_status_update(new_bet.bet_id, scraper)
        new_bet.status = status
        new_bet.ref_id = ref_id
        new_bet.fail_reason = fail_reason
        if status != "SUCCESS":
            _LAST_BET_TIME[account_id] = _LAST_BET_TIME.get(account_id, 0) - 10
        session.commit()
        if _RETRY_ON_ODDS_UPDATE and new_odds and min_odds and new_odds[0] > min_odds and new_odds[1] is not None:
            # Retry with new odds
            logger.info(f"Odds changed from {line.last_odds} --> {new_odds[0]} > {min_odds}. Retrying bet.")
            # Get new price id
            _, new_price_id = get_new_price_and_price_id(line.outcome_id)
            if new_price_id:
                # logger.info(f"PriceId changed from {line.price_id} --> {new_price_id}")
                line.price_id = new_price_id
                line.last_odds = new_odds[0]
                _LAST_BET_TIME[account_id] = _LAST_BET_TIME.get(account_id, 0) - 60
                return await place_bet(
                    session, line, alert, amount, wait_for_status_update, None, account_id=account_id
                )

    session.commit()

    logger.info(cyan(f"Bet placed: {new_bet}"))
    return new_bet


async def get_max_bet_amount(line: Line, scraper = None, account_id: int = conf.Bovada.ACCOUNT_ID) -> tuple[float, float]:
    """Get max bet amount."""
    if time.time() - _LAST_BET_TIME.get(account_id, 0) < conf.Bovada.BET_TIMEOUT:
        logger.info(
            f"Another bet was placed too recently {time.time() - _LAST_BET_TIME.get(account_id, 0):.1f}s/{conf.Bovada.BET_TIMEOUT}s"
        )
        return 0.0, 0.0
    if not scraper:
        scraper = bv.get_scraper(auth=True, account_id=account_id)
    current_balance = await bv.get_balance(scraper=scraper, account_id=account_id)
    if current_balance < 0.50:
        return 0.0, 0.0
    resp = requests.post(
        bv.MAX_BET_URL,
        headers=bv.get_headers_with_auth(base_headers=scraper.headers, account_id=account_id),
        json=build_payload(line, 1),
        proxies=conf.Bovada.PROXY.get_dict(conf.Bovada.USE_BET_PROXY),
        verify=False,
    )
    if resp.status_code != 200:
        logger.error(f"Failed to get max bet amount: {resp.status_code} - {resp.text}")
        return 0.0, 0.0
    try:
        max_bet = float(resp.json().get("maxStake"))
        return min(min(max_bet, current_balance*MAX_PERC), conf.Bovada.MAX_BET), max_bet
    except Exception as e:
        logger.error(f"Failed to parse max bet amount: {e}. Response: {resp.json()}")
        return 0.0, 0.0


def get_new_price_and_price_id(outcome_id: str) -> Optional[tuple[int, str]]:
    # logger.info(f"Getting new price id for outcome: '{outcome_id}'")
    resp = requests.get(bv.OUTCOME_UPDATE_URL.format(outcome_id=outcome_id))
    if resp.status_code != 200:
        logger.error(f"Failed to get new price id: {resp.status_code} - {resp.text}")
        return
    try:
        return (
            odds.decimal_to_american(float(resp.json().get("selections")["selection"][0]["price"])),
            resp.json().get("selections")["selection"][0]["priceId"]
        )
    except Exception as e:
        logger.error(f"Failed to parse new price id: {e}. Response: {resp.json()}")
        return


def _parse_bet_id_from_response(response: requests.Response) -> any:
    """Parse bet id from response."""
    try:
        return response.json().get("key")
    except Exception as e:
        try:
            return response.text.split("<key>")[-1].split("</key>")[0]
        except Exception as e:
            logger.error(f"Failed to parse bet id: {e}. Response: {response.text}")
            return ""


def get_bet_status_update(
    bet_id: str, scraper = None, n_tries: int = 2, account_id: int = conf.Bovada.ACCOUNT_ID
) -> (str, str, str, str):
    """Get bet status update."""
    if not scraper:
        scraper = bv.get_scraper(auth=True, account_id=account_id)
    status, ref_id, new_odds, fail_reason = _get_bet_status_update(bet_id, scraper)
    for _ in range(n_tries):
        if status in ["PENDING", "PLACING"]:
            time.sleep(0.4)
            status, ref_id, new_odds, fail_reason = _get_bet_status_update(bet_id, scraper)
            continue
        return status, ref_id, new_odds, fail_reason
    return status, ref_id, new_odds, fail_reason


def _get_bet_status_update(bet_id: str, scraper = None, account_id: int = conf.Bovada.ACCOUNT_ID) -> (str, str, int, str):
    """Get bet status update."""
    time.sleep(0.1)
    if not scraper:
        scraper = bv.get_scraper(auth=True, account_id=account_id)
    new_odds = []
    fail_reason = None
    url = bv.BETSLIP_STATUS_URL.format(bet_id)
    scraper.headers["Content-Type"] = "application/json"
    response = requests.get(
        url,
        headers=bv.get_headers_with_auth(base_headers=scraper.headers, account_id=account_id),
        proxies=conf.Bovada.PROXY.get_dict(conf.Bovada.USE_BET_PROXY),
        verify=False,
    )

    if response.status_code != 200:
        logger.error(red(f"Failed to get bet status for bet {bet_id}: {response.status_code} - {response.text}"))
        return "PENDING", "", new_odds, f"{response.status_code} - {response.text}"
    try:
        resp_json = xmltodict.parse(response.text)["ns2:betslip"]
        # print(json.dumps(resp_json, indent=4))
        status = resp_json.get("bets").get("bet").get("response").get("status")
        betref = resp_json.get("bets").get("bet").get("betRef")
        if status == "FAIL":
            fail_reason = None
            try:
                print(resp_json)
                fail_reason = resp_json.get("bets").get("bet").get("response").get("error").get("message")
                args = resp_json.get("bets").get("bet").get("response").get("error").get("args", {})
                new_price_id = resp_json.get("selections", {}).get("selection", {}).get("priceId")
                if "outcomeDescription" in args:
                    args.pop("outcomeDescription")
                    args.pop("eventDescription")
                _new_odds = [x["value"] for x in args["entry"] if x["key"] == "currentPrice"]
                _new_odds = int(_new_odds[0]) if _new_odds else None
                if _new_odds:
                    new_odds = [_new_odds, new_price_id]
            except:
                logger.error(resp_json)
                fail_reason = fail_reason or "Unknown"
                args = None

            logger.error(red(f"Failed to place bet: {fail_reason} - {new_odds}"))
        return status, betref, new_odds, fail_reason
    except Exception as e:
        logger.error(f"Failed to parse bet status: {e}. Response: {resp_json}")
        return "PARSE_FAILED", "", new_odds, fail_reason
