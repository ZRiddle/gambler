import time
from typing import Optional

import requests
import re

from sqlalchemy.orm import Session

from src import global_config as conf
from src.bet.utils import red, cyan
from src.utils import odds
from src.db import Line, Bet, PodAlert, Book
from src.book.sbetting import logger
from src.book.sbetting.build_payload import build_payload, build_addline_payload
from src.book.sbetting import core as bo
from src.utils.amounts import round_amount

_RETRY_ON_ODDS_UPDATE = True


async def place_bet(
    session: Session,
    line: Line,
    alert: PodAlert = None,
    amount: float = 1.0,
    force: bool = False,
    retry: bool = False,
    account_id: int = conf.SBetting.ACCOUNT_ID,
    **kwargs,
) -> Optional[Bet]:
    """Place a bet.

    Args:
        session: DB session.
        line: Line to bet on.
        amount: Bet amount.
        alert: Alert associated with bet.
        force: Force bet placement and ignore existing bets.
        retry: If this is a retry already.
        account_id: acc id.
    """
    if not conf.SBetting.IS_BETTING_ACTIVE:
        logger.info("SBetting bet is not active. Skipping.")
        return
    # First check if bet exists
    if not force and Bet.get_by_line_id(session, line, include_outcome_id=True, account_id=account_id):
        logger.info(f"Bet already exists for line {line.id}")
        return
    # Add line to session
    session.add(line)
    session.commit()
    session.refresh(line)
    # If positive odds, reduce bet amount so that the to_win amount = amount
    amount_win = odds.compute_win_amount(amount, line.last_odds)
    if amount < 1 or amount_win < 1:
        amount = max(1.0, odds.compute_bet_amount(1.0, line.last_odds))
        logger.info(f"Bet amount too low: (${amount}, ${amount_win}) --> {amount}")
    max_amount, line_max_bet = await get_max_bet_amount(line)
    try:
        line.max_bet = line_max_bet
    except Exception as e:
        logger.error(f"Failed to update line max bet: {e}")
    if amount > max_amount:
        logger.info(f"Bet amount too high. Reducing to max amount: ${amount} -> ${max_amount}")
        amount = max_amount
    else:
        old_amount = amount
        amount = round_amount(amount)
        logger.info(f"Rounded bet amount from ${old_amount} -> ${amount}")

    if amount < 1:
        return

    scraper = bo.get_scraper(auth=True)
    use_fp = False
    if await is_free_play_available(line, scraper=scraper):
        fp_balance = await bo.get_balance(return_fp_amount=True)
        if fp_balance >= 1.0:
            if amount > fp_balance:
                amount = fp_balance
            logger.info(f"Using FreePlay for line {line.id}. FP balance: ${fp_balance}")
            use_fp = True

    payload = build_payload(line, amount, use_fp)
    book_id = Book.get_id_by_name(session, bo.SITE_NAME)

    new_bet = Bet(
        book_id=book_id,
        event_id=line.event_id,
        line_id=line.id,
        alert_id=alert.id if alert else 0,
        bet_amount=amount,
        to_win=odds.compute_win_amount(amount, line.last_odds),
        odds=line.last_odds,
    )
    session.add(new_bet)
    session.commit()
    session.refresh(new_bet)
    logger.info(f"Placing bet {new_bet} with amount {amount}")

    resp = scraper.post(
        bo.BETSLIP_URL,
        json=payload,
        proxies=conf.SBetting.PROXY.get_dict(conf.SBetting.USE_BET_PROXY),
    )
    session.commit()

    if resp.status_code == 401:
        logger.info(f"Auth token expired. Refreshing and retrying")
        await bo.refresh_auth_token()
        time.sleep(1)
        scraper = bo.get_scraper(auth=True)
        resp = scraper.post(
            bo.BETSLIP_URL,
            json=payload,
            proxies=conf.SBetting.PROXY.get_dict(conf.SBetting.USE_BET_PROXY),
        )

    if resp.status_code != 200:
        logger.error(red(f"Failed to place bet: {resp.status_code} - {resp.text}"))
        new_bet.status = "FAIL"
        new_bet.fail_reason = f"{resp.status_code} - {resp.text}"
        session.commit()
        return new_bet

    resp_json = resp.json()
    if resp_json.get("errors"):
        new_bet.status = "FAIL"
        new_bet.fail_reason = resp_json.get("errors", [{}])[0].get("description")
        session.commit()
        logger.error(
            red(f"Failure to place bet: {resp_json.get('errors')[0]['description']} - {line.event.betonline_link}")
        )
        logger.error(cyan(f"Bet failed: {new_bet}"))

        if new_bet.fail_reason == "The line is not available." and not retry:
            logger.info("Retrying bet placement.")
            time.sleep(10)
            return await place_bet(session, line, alert, amount, force, retry=True)

        if _RETRY_ON_ODDS_UPDATE and "Odds change from" in new_bet.fail_reason:
            # Parse new odds from text "Odds change from +117 to +113"
            numbers = re.findall(r'[+-]?\d+', new_bet.fail_reason)
            new_odds = int(numbers[-1]) if numbers else None
            if new_odds > alert.no_vig_price + 1:
                logger.info(f"New Odds {new_odds} > {alert.no_vig_price} No-Vig. Retrying.")
                line.last_odds = new_odds
                return await place_bet(session, line, alert, amount)
        return new_bet

    new_bet.bet_id = _parse_bet_id_from_response(resp)
    if not new_bet.bet_id:
        new_bet.status = "FAIL"
        new_bet.fail_reason = f"Failed to parse bet id from response: {resp.text}"
        logger.error(red(f"Failed to parse bet id from response: {resp.text}"))
    else:
        new_bet.status = "SUCCESS"
    logger.info(cyan(f"Bet placed: {new_bet}"))
    session.commit()

    return new_bet


async def is_free_play_available(line: Line, scraper=None) -> bool:
    """Check if free play is available."""
    if not scraper:
        scraper = bo.get_scraper(auth=True)
    payload = build_addline_payload(line)
    resp = scraper.post(
        bo.BETSLIP_INFO_URL,
        json=payload,
        proxies=conf.SBetting.PROXY.get_dict(conf.SBetting.USE_BET_PROXY),
    )
    if resp.status_code == 401:
        logger.info(f"Auth token expired. Refreshing and retrying")
        await bo.refresh_auth_token()
        time.sleep(0.4)
        scraper = bo.get_scraper(auth=True)
        resp = scraper.post(
            bo.BETSLIP_INFO_URL,
            json=payload,
            proxies=conf.SBetting.PROXY.get_dict(conf.SBetting.USE_BET_PROXY),
        )
    if resp.status_code != 200:
        logger.error(f"Failed to check free play: {resp.status_code} - {resp.text[:200]}")
        return False
    try:
        return resp.json().get("pickDetails", {}).get("isFreePlayAllowed", False)
    except Exception as e:
        logger.error(f"Failed to parse free play response: {resp.text[:100]} - {e}")
        return False


async def get_max_bet_amount(line: Line) -> tuple[float, float]:
    """Get max bet amount.

    Response looks like this:
    {
        "straightRiskMax": [
            {
                "riskMax": 500,
                "errorCode": 0,
                "errorDescription": null
            }
        ],
        "parlayRiskMax": null,
        "robinRiskMax": [],
        "teaserRiskMax": null,
        "ifBetRiskMax": [],
        "reverseRiskMax": null
    }
    """
    current_balance = await bo.get_balance() * 0.8
    payload = build_payload(line, 0)
    scraper = bo.get_scraper(auth=True)
    resp = scraper.post(
        bo.BETSLIP_MAX_URL,
        json=payload,
        proxies=conf.SBetting.PROXY.get_dict(conf.SBetting.USE_BET_PROXY),
    )
    if resp.status_code == 401:
        logger.info(f"Auth token expired. Refreshing and retrying")
        await bo.refresh_auth_token()
        time.sleep(0.4)
        scraper = bo.get_scraper(auth=True)
        resp = scraper.post(
            bo.BETSLIP_MAX_URL,
            json=payload,
            proxies=conf.SBetting.PROXY.get_dict(conf.SBetting.USE_BET_PROXY),
        )
    if resp.status_code != 200:
        logger.error(f"Failed to get max bet amount: {resp.status_code} - {resp.text}")
        return 0.0, 0.0
    try:
        max_bet = resp.json().get("straightRiskMax")[0].get("riskMax")
        return round(min(min(max_bet, current_balance), conf.SBetting.MAX_BET), 2), max_bet
    except Exception as e:
        logger.error(f"Failed to parse max bet amount: {e}. Response: {resp.json()}")
        return 0.0, 0.0


def _parse_bet_id_from_response(response: requests.Response) -> str:
    """Parse bet id from response."""
    try:
        return response.json().get("ticketNumbers")[0]
    except Exception as e:
        logger.error(f"Failed to parse bet id: {e}. Response: {response.json()}")
        return ""
