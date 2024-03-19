import time
from typing import Optional

import requests

from sqlalchemy.orm import Session

from src import global_config as conf
from src import odds
from src.db import Line, Bet, PodAlert, Book
from src.nitro import core as nb
from src.nitro.core import logger


def place_bet(
    session: Session,
    line: Line,
    alert: PodAlert = None,
    amount: float = 1.0,
    force: bool = False,
    **kwargs,
) -> Bet:
    """Place a bet.

    Args:
        session: DB session.
        line: Line to bet on.
        amount: Bet amount.
        alert: Alert associated with bet.
        force: Force bet placement and ignore existing bets.
    """
    if not conf.Nitro.IS_BETTING_ACTIVE:
        logger.info("Nitro bet is not active. Skipping.")
        return
    # First check if bet exists
    if not force and Bet.get_by_line_id(session, line, include_outcome_id=True):
        logger.info(f"Bet already exists for line {line.id}")
        return
    amount_mbtc = nb.dollar_to_mbtc(amount)
    min_amount = 0.03 * nb.get_mbtc_price()
    if amount < min_amount:
        logger.info(f"Bet amount too low: {amount}")
        amount_mbtc = 0.03
        amount = min_amount
    max_amount = get_max_bet_amount(line)
    # logger.info(f"Max bet amount: ${max_amount}")
    if amount > max_amount:
        logger.info(f"Bet amount (${amount}) too high. Betting max: ${max_amount}")
        amount = max_amount
        amount_mbtc = nb.dollar_to_mbtc(amount)
    if amount < 1:
        return

    book_id = Book.get_id_by_name(session, nb.SITE_NAME)
    new_bet = Bet(
        book_id=book_id,
        event_id=line.event_id,
        line_id=line.id,
        alert_id=alert.id if alert else 0,
        bet_amount=amount_mbtc,
        to_win=odds.compute_win_amount(amount_mbtc, line.last_odds),
        odds=line.last_odds,
    )
    response = requests.post(
        nb.BETSLIP_URL,
        json=build_payload(line, amount_mbtc),
        cookies=nb.get_cookies_with_auth(),
    )

    session.add(new_bet)
    session.commit()
    logger.info(f"Placing bet {new_bet} with amount {amount}")

    if response.status_code != 200:
        logger.error(f"Failed to place bet: {response.status_code} - {response.text}")
        new_bet.status = "FAIL"
        new_bet.fail_reason = f"{response.status_code} - {response.text}"
        session.commit()
        return new_bet

    new_bet.bet_id, error_message = _parse_bet_id_from_response(response)
    if not new_bet.bet_id:
        new_bet.status = "FAIL"
        new_bet.fail_reason = error_message
        session.commit()
        return new_bet
    new_bet.status = "SUCCESS"
    logger.info(f"Bet placed: {new_bet.bet_id}")
    session.commit()


    logger.info(f"Bet placed: {new_bet}")
    return new_bet


def build_payload(line: Line, amount: float) -> dict:
    return {
        "BetType": "single",
        "AcceptBetterOdds": 0,
        "IsInsured": False,
        "Selections": [
            {
                "Items": [
                    {
                        "ID": line.outcome_id,
                        "OddValue": line.price_id,
                        "IsBanker": False,
                        "PitcherOption": 0
                    }
                ],
                "Stake": amount
            }
        ]
    }


def get_max_bet_amount(line: Line) -> float:
    """Get max bet amount.

    TODO - not sure how to get this yet. Will just do something basic.
    """
    current_balance = nb.get_balance()
    # Just do 10% of balance or $250 for now
    return min(current_balance * 0.1, 250)


def _parse_bet_id_from_response(response: requests.Response) -> Optional[str]:
    """Parse bet id from response.

    {
        "Message": "Bet placed successfully. Ticket#: 35235842 ",
        "TicketItemIDs": [
            36988414
        ]
    }
    """
    try:
        resp = response.json()
        if "Message" in resp:
            if "Bet placed successfully" in resp["Message"]:
                logger.info(f"{resp['Message']}")
                return resp["Message"].split("#")[-1].strip()
            logger.info(f"Failed to place bet: {resp['Message']}")
            return None
        if "ErrorMessage" in resp:
            logger.error(f"Failed to place bet: {resp['ErrorMessage']}")
            return None
    except Exception as e:
        logger.error(f"Failed to parse bet id: {e}. Response: {response.json()}")
        return None
