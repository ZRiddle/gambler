import json
import time

import requests

from sqlalchemy.orm import Session

from src import global_config as conf
from src.bet.utils import red, cyan
from src.utils import odds
from src.db import Line, Bet, PodAlert, Book
from src.book.everygame import logger
from src.book.everygame import core as eg
from src.utils.amounts import round_amount
from src.utils.proxy import get_smart_proxy_dict

_HEADERS = {k: v for k,v in eg.HEADERS.items()}
_HEADERS["Content-Type"] = "application/x-www-form-urlencoded; charset=UTF-8"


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
    if not conf.EveryGame.IS_BETTING_ACTIVE:
        logger.info("EveryGame bet is not active. Skipping.")
        return
    # First check if bet exists
    if not force and Bet.get_by_line_id(session, line, include_outcome_id=True):
        logger.info(f"Bet already exists for line {line.id}")
        return
    # Add line to session
    session.add(line)
    session.commit()
    max_bet_amount, line_max_bet = get_max_bet_amount(line)
    try:
        line.max_bet = line_max_bet
    except Exception as e:
        logger.error(f"Failed to update line max bet: {e}")
    # logger.info(f"Max bet amount: ${max_bet_amount}")
    if amount < 1:
        logger.info(f"Bet amount too low: ${amount} - setting to min: $1.00")
        amount = 1.0
    if amount > max_bet_amount:
        logger.info(f"Bet amount too high: ${amount} - setting to max: ${max_bet_amount}")
        amount = max_bet_amount
    else:
        old_amount = amount
        amount = round_amount(amount)
        logger.info(f"Rounded bet amount from ${old_amount} -> ${amount}")

    if amount < 1:
        return

    s = requests.session()
    if not clear_bet_slip(s):
        return
    if not add_to_betslip(s, line, amount):
        return
    book_id = Book.get_id_by_name(session, eg.SITE_NAME)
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
    time.sleep(0.3)
    logger.info(f"Placing bet {new_bet} with amount {amount}")
    s.cookies.set_cookie(requests.cookies.create_cookie(
        name=".ASPXFORMSAUTH",
        value=eg.get_cookies_with_auth()[".ASPXFORMSAUTH"]
    ))
    response = s.post(
        eg.BETSLIP_URL,
        headers=eg.HEADERS,
        proxies=get_smart_proxy_dict(conf.EveryGame.USE_BET_PROXY),
    )
    session.commit()

    if response.status_code == 401:
        logger.info(red(f"Auth token expired!"))
        new_bet.status = "FAIL"
        new_bet.fail_reason = "AUTH"
        session.commit()
        return

    if response.status_code != 200:
        logger.error(red(f"Failed to place bet: {response.status_code} - {response.text}"))
        new_bet.status = "FAIL"
        new_bet.fail_reason = f"{response.status_code} - {response.text}"
        session.commit()
        return new_bet

    new_bet.bet_id, errors = _parse_bet_id_from_response(response)
    if not new_bet.bet_id:
        logger.error(red(f"Failed to parse bet id from response: {errors}"))
        new_bet.status = "FAIL"
        new_bet.fail_reason = json.dumps(errors)
    else:
        new_bet.status = "SUCCESS"
        logger.info(cyan(f"Bet placed: {new_bet}"))
    session.commit()
    return new_bet


def get_max_bet_amount(line: Line) -> tuple[float, float]:
    """Get max bet amount.

    Response looks like:
    {
        "OptionID": 67988172,
        ...
        "MaxStakeConsumed": false,
        "MaxWinExceeded": false,
        "Stake": 1250.00,
    }
    """
    current_balance = eg.get_balance()
    req_session = requests.session()
    req_session.cookies.set_cookie(requests.cookies.create_cookie(
        name=".ASPXFORMSAUTH",
        value=eg.get_cookies_with_auth()[".ASPXFORMSAUTH"]
    ))
    add_to_betslip(req_session, line, 0, verbose=False)
    payload = "stake=&max=true&exceeded="
    resp = req_session.post(
        eg.BETSLIP_SET_STAKE_URL,
        data=payload,
        headers=_HEADERS,
        proxies=get_smart_proxy_dict(conf.EveryGame.USE_BET_PROXY),
    )
    if resp.status_code != 200:
        logger.error(f"Failed to get max bet amount: {resp.status_code} - {resp.text}")
        return 0.0, 0.0
    try:
        data = resp.json()
        max_bet = float(data.get("Stake") or data["MaxStake"])
        return min(min(current_balance*0.5, max_bet), conf.EveryGame.MAX_BET), max_bet
    except Exception as e:
        logger.error(f"Failed to parse max bet amount: {resp.text} - {e}")
    return 0.0, 0.0


def clear_bet_slip(s: requests.Session) -> bool:
    """Clear bet slip."""
    time.sleep(0.3)
    resp = s.post(
        eg.BETSLIP_CLEAR_URL,
        headers=_HEADERS,
        cookies=eg.get_cookies_with_auth(),
        proxies=get_smart_proxy_dict(conf.EveryGame.USE_BET_PROXY),
    )
    if resp.status_code != 200:
        logger.error(f"Failed to clear bet slip: {resp.status_code} - {resp.text}")
        return False
    return True


def add_to_betslip(
    s: requests.Session,
    line: Line,
    amount: float,
    verbose: bool = True,
) -> bool:
    time.sleep(0.3)
    points = line.value
    if not points:
        points = "NaN"
    payload = f"stake={amount}&odds={line.price_id}&points={points}"
    resp = s.post(
        eg.BETSLIP_ADD_URL.format(line.outcome_id),
        data=payload,
        headers=_HEADERS,
        cookies=eg.get_cookies_with_auth(),
        proxies=get_smart_proxy_dict(conf.EveryGame.USE_BET_PROXY),
    )

    if resp.status_code != 200:
        logger.error(f"Failed to add to bet slip: {resp.status_code} - {resp.text}")
        return False
    if verbose:
        logger.info(f"Added to bet slip: {line} - ${amount:.2f}")
    return True


def _parse_bet_id_from_response(response: requests.Response) -> tuple[str, str]:
    """Parse bet id from response."""
    # TODO - catch errors
    """
    {"SingleBets":[{"OptionID":67606908,"Event":"Duke @ Miami-Florida",
    "Market":"1st Half Total","Type":"1st Half Total","Points":"70","Related":false,"NonParlayable":false,
    "ToteBet":false,"OddsChanged":false,"PointsChanged":false,"Parlayed":null,
    "TeaseredPoints":null,"BetID":3,"Name":"1st Half Total OVER","Odds":1.9091,"OddsText":"-110","MinStake":1.00,
    "MaxStake":550.00,"LimitExceeded":false,"Disabled":false,"MaxStakeConsumed":false,"MaxWinExceeded":false,"Stake":50,
    "OddsDec":"1.90","OddsFrc":"10/11","OddsCnt":"-110"}],"MultiBets":[],"ScorecastBets":[],"TeaserBets":[],
    "MaxWin":100000,"MaxSelections":14,"Balance":38.44,"HasNonCombinable":false,"PurchaseID":null}
    """
    try:
        resp_json = response.json()
        purchase_id = resp_json["PurchaseID"]
        if purchase_id:
            return purchase_id, None
        possible_errors = {
            "LimitExceeded": resp_json["SingleBets"][0]["LimitExceeded"],
            "Disabled": resp_json["SingleBets"][0]["Disabled"],
        }
        return purchase_id, possible_errors
    except Exception as e:
        logger.error(f"Failed to parse bet id from response: {e}")
        return None, str(e)
