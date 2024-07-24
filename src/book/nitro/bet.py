from typing import Optional

import requests

from sqlalchemy.orm import Session

from src import global_config as conf
from src.utils import odds
from src.bet.utils import red, cyan
from src.db import Line, Bet, PodAlert, Book
from src.book.nitro import core as nb
from src.book.nitro.core import logger
from src.utils.amounts import round_amount

MIN_BET_AMOUNT = 3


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
    if amount < MIN_BET_AMOUNT:
        logger.info(f"Bet amount too low: {amount}")
        amount = MIN_BET_AMOUNT

    scraper = nb.get_scraper(auth=True)
    max_amount, line_max_bet = get_max_bet_amount(line, scraper)
    try:
        line.max_bet = line_max_bet
    except Exception as e:
        logger.error(f"Failed to update line max bet: {e}")
    if amount > max_amount:
        logger.info(f"Bet amount (${amount}) too high. Betting max: ${max_amount}")
        amount = max_amount
    else:
        old_amount = amount
        amount = round_amount(amount)
        logger.info(f"Rounded bet amount from ${old_amount} -> ${amount}")

    if amount < MIN_BET_AMOUNT:
        return

    amount_mbtc = nb.dollar_to_mbtc(amount)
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
    response = scraper.post(
        nb.BETSLIP_URL,
        json=build_bet_payload(line, amount_mbtc),
        headers=nb.HEADERS,
    )

    session.add(new_bet)
    session.commit()
    session.refresh(new_bet)
    logger.info(f"Placing bet {new_bet} with amount {amount}")

    if response.status_code != 200:
        logger.error(red(f"Failed to place bet: {response.status_code} - {response.text[:30]}"))
        new_bet.status = "FAIL"
        new_bet.fail_reason = f"{response.status_code} - {response.text[:30]}"
        session.commit()
        return new_bet

    new_bet.bet_id, error_message = _parse_bet_id_from_response(response)
    if not new_bet.bet_id:
        new_bet.status = "FAIL"
        new_bet.fail_reason = error_message
        session.commit()
        return new_bet
    new_bet.status = "SUCCESS"
    session.commit()

    logger.info(cyan(f"Bet placed: {new_bet}"))
    return new_bet


def build_bet_payload(line: Line, amount: float) -> dict:
    pitcher_option = 0
    if line.event.league in ["MLB", "NPB", "Japan NPB Reserve League"] and line.market == "MoneyLine" and line.period == "Game":
        pitcher_option = 4
    if line.event.league == "NPB" and line.market == "MoneyLine" and line.period == "Game":
        pitcher_option = 1
    return {
        "BetType": "single",
        "AcceptBetterOdds": 1,
        "IsInsured": False,
        "Selections": [
            {
                "Items": [
                    {
                        "ID": int(line.outcome_id),
                        "OddValue": float(line.price_id),
                        "IsBanker": False,
                        "PitcherOption": pitcher_option
                    }
                ],
                "Stake": str(amount)
            }
        ]
    }


def get_max_bet_amount(line: Line, scraper=None) -> tuple[float, float]:
    """Get max bet amount.

    Not clear how to get this.
    For now, just return 10% of balance.
    """
    if nb.get_balance(scraper=scraper) < MIN_BET_AMOUNT*2:
        return 0.0, 0.0
    if scraper is None:
        scraper = nb.get_scraper(auth=True)
    current_balance = nb.get_balance(scraper=scraper)
    return round(min(current_balance * 0.5, conf.Nitro.MAX_BET), 2), conf.Nitro.MAX_BET


def _parse_bet_id_from_response(response: requests.Response) -> tuple[Optional[str], Optional[str]]:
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
                return resp["Message"].split("#:")[-1].strip(), None
            logger.info(red(f"Failed to place bet: {resp['Message']}"))
            return None, resp['Message']
        if "ErrorMessage" in resp:
            logger.error(red(f"Failed to place bet: {resp['ErrorMessage']}"))
            return None, resp['ErrorMessage']
    except Exception as e:
        logger.error(red(f"Failed to parse bet id: {e}. Response: {response.json()}"))
        return None, str(e)
