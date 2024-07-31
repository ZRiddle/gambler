import time
from typing import Optional, Dict

import requests

from sqlalchemy.orm import Session

from src import global_config as conf
from src.utils import odds
from src.bet.utils import red, cyan
from src.db import Line, Bet, PodAlert, Book
from src.book.betwhale import core as bw
from src.book.betwhale.core import logger
from src.utils.amounts import round_amount

MIN_BET_AMOUNT = 3.0
MIN_ODDS = -200  # Min odds while bonus is active is -200...
_LAST_BET_TIME: Dict[int, float] = {}


def place_bet(
    session: Session,
    line: Line,
    alert: PodAlert = None,
    amount: float = 1.0,
    force: bool = False,
    account_id: int = conf.BetWhale.ACCOUNT_ID,
    **kwargs,
) -> Bet:
    """Place a bet.

    Args:
        session: DB session.
        line: Line to bet on.
        amount: Bet amount.
        alert: Alert associated with bet.
        force: Force bet placement and ignore existing bets.
        account_id: Account ID to use for bet placement.
    """
    global _LAST_BET_TIME
    last_bet_time = _LAST_BET_TIME.get(account_id, 0)
    if not conf.BetWhale.IS_BETTING_ACTIVE:
        logger.info("BetWhale bet is not active. Skipping.")
        return
    # First check if bet exists
    existing_bet = Bet.get_by_line_id(session, line, include_outcome_id=True, account_id=account_id)
    if not force and existing_bet:
        logger.info(f"Bet already exists for line {line.id} - {existing_bet}")
        if existing_bet.event.league != "MLB":
            return
        logger.info(f"But it's baseball, so we're going to ignore it.")
    if time.time() - last_bet_time < conf.BetWhale.BET_TIMEOUT:
        logger.info(
            f"Another bet was placed too recently {time.time() - last_bet_time:.1f}s/{conf.BetWhale.BET_TIMEOUT}s"
        )
        return
    session.add(line)
    session.commit()
    session.refresh(line)
    if amount < MIN_BET_AMOUNT:
        logger.info(f"Bet amount too low: {amount}")
        amount = MIN_BET_AMOUNT

    if line.last_odds < MIN_ODDS:
        logger.info(f"Odds too low: {line.last_odds} < {MIN_ODDS}. Skipping.")
        return
    scraper = bw.get_scraper(auth=True)
    del scraper.headers["Host"]
    scraper.headers["Referer"] = "https://frame.betwhale.ag/sport"
    scraper.headers["Origin"] = "https://frame.betwhale.ag"
    max_amount, line_max_bet = get_max_bet_amount(line, scraper, account_id)
    try:
        line.max_bet = line_max_bet
    except Exception as e:
        logger.error(f"Failed to update line max bet: {e}")
    # logger.info(f"Max bet amount: ${max_amount}")
    if amount > max_amount:
        logger.info(f"Bet amount (${amount}) too high. Betting max allowed: ${max_amount}")
        amount = max_amount
    else:
        old_amount = amount
        amount = round_amount(amount)
        logger.info(f"Rounded bet amount from ${old_amount} -> ${amount}")

    if amount < conf.BetWhale.MIN_BET_AMOUNT:
        logger.info(f"Bet amount too low: {amount}. skipping.")
        return

    book_id = Book.get_id_by_name(session, bw.SITE_NAME)
    new_bet = Bet(
        book_id=book_id,
        event_id=line.event_id,
        line_id=line.id,
        alert_id=alert.id if alert else 0,
        bet_amount=amount,
        to_win=odds.compute_win_amount(amount, line.last_odds),
        odds=line.last_odds,
        account_id=account_id,
    )
    response = scraper.post(
        bw.BETSLIP_URL,
        json=build_bet_payload(line, amount),
        proxies=conf.BetWhale.PROXY.get_dict(conf.BetWhale.USE_BET_PROXY),
    )
    _LAST_BET_TIME[account_id] = time.time()

    session.add(new_bet)
    session.commit()
    session.refresh(new_bet)
    logger.info(f"Placing bet {new_bet} with amount {amount}")

    if response.status_code != 200:
        logger.error(red(f"Failed to place bet: {response.status_code} - {response.text[:30]}"))
        new_bet.status = "FAIL"
        new_bet.fail_reason = f"{response.status_code} - {response.text[:30]}"
        session.commit()
        _LAST_BET_TIME[account_id] = _LAST_BET_TIME.get(account_id, 0) - 10
        return new_bet

    new_bet.bet_id, error_message = _parse_bet_id_from_response(response)
    if not new_bet.bet_id:
        new_bet.status = "FAIL"
        new_bet.fail_reason = error_message
        session.commit()
        _LAST_BET_TIME[account_id] = _LAST_BET_TIME.get(account_id, 0) - 10
        return new_bet
    new_bet.status = "SUCCESS"
    session.commit()

    logger.info(cyan(f"Bet placed: {new_bet}"))
    return new_bet


def build_bet_payload(line: Line, amount: float) -> dict:
    pitcher_option = 0
    if line.event.league in ["MLB", "NPB", "Japan NPB Reserve League"] and line.market == "MoneyLine" and line.period == "Game":
        pitcher_option = 4
    if line.event.league in ["NPB", "KBO"] and line.market == "MoneyLine" and line.period == "Game":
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


def get_max_bet_amount(line: Line, scraper=None, account_id: int = conf.BetWhale.ACCOUNT_ID) -> tuple[float, float]:
    """Get max bet amount."""
    if time.time() - _LAST_BET_TIME.get(account_id, 0) < conf.BetWhale.BET_TIMEOUT:
        logger.info(
            f"Another bet was placed too recently {time.time() - _LAST_BET_TIME.get(account_id, 0):.1f}s/{conf.BetWhale.BET_TIMEOUT}s"
        )
        return 0.0, 0.0
    if scraper is None:
        scraper = bw.get_scraper(auth=True)
        del scraper.headers["Host"]
        scraper.headers["Referer"] = "https://frame.betwhale.ag/sport"
        scraper.headers["Origin"] = "https://frame.betwhale.ag"
    current_balance = await bw.get_balance(account_id=account_id)
    if current_balance < MIN_BET_AMOUNT/conf.BetWhale.FRAC_MAX:
        return 0.0, 0.0
    resp = scraper.post(
        bw.MAX_BET_URL,
        json=build_bet_payload(line, 0),
        proxies=conf.BetWhale.PROXY.get_dict(conf.BetWhale.USE_BET_PROXY),
    )
    if resp.status_code != 200:
        logger.error(f"Failed to get max bet amount: {resp.status_code} - {resp.text}")
        return 0, 0.0
    return (
        min(round(min(float(resp.json()), current_balance * conf.BetWhale.FRAC_MAX), 2), conf.BetWhale.MAX_BET),
        float(resp.json()),
    )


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
            # if "Reason:Ticket is declined" in resp["ErrorMessage"]:
            #     bw.refresh_auth_if_bad(force=True)
            return None, resp['ErrorMessage']
    except Exception as e:
        logger.error(red(f"Failed to parse bet id: {e}. Response: {response.json()}"))
        return None, str(e)


if __name__ == "__main__":
    import sys
    from src.db import get_session
    # 812633 - odds are -294, so it should fail
    # 812657 - odds are -196, so it should succeed

    bet_id = int(sys.argv[1])
    # Place a test bet
    with get_session() as session:
        line = session.query(Line).filter_by(id=bet_id).first()
        logger.info(f"Placing bet on line {line}")
        place_bet(session, line, amount=10, force=True)

