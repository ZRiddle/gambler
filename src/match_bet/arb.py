"""Find Arb lines and place bets."""

import datetime as dt
import time
import warnings
from sqlalchemy import exc as sa_exc
from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from src.db import get_session, Event
from src.pod import maps
from src.bovada import scrape as bv
from src.betonline import scrape as bo
from src.everygame import scrape as eg

from src.match_bet.core import *

warnings.simplefilter("ignore", category=sa_exc.SAWarning)

_BATCH_SIZE = 1000
_SLEEP_TIME = 0.1
_PLACE_BETS = True


def handle_arb_pair(session: Session, match_pair: MatchPair):
    match_pair.log()
    if _PLACE_BETS:
        session.add(match_pair.line1)
        session.add(match_pair.line2)
        session.commit()

        bet_fcn1 = maps.BET_FCN_BY_BOOK[match_pair.line1.book.name.lower()]
        bet_fcn2 = maps.BET_FCN_BY_BOOK[match_pair.line2.book.name.lower()]
        amount1, amount2 = match_pair.get_bet_amounts()

        bet1 = bet_fcn1(session, match_pair.line1, amount=amount1)
        if not bet1 or bet1.status in ["FAIL", "REQUEST_FAILED"]:
            logger.info(f"Bet1 failed: {bet1}. Not placing bet2")
            return
        bet2 = bet_fcn2(session, match_pair.line2, amount=amount2)


def search_event(session: Session, event: Event):
    logger.info(f"Searching Event: {event}")

    bv_lines = bv.get_event_lines(session, event, commit=False, ignore_time_filter=True)
    bo_lines = bo.get_event_lines(session, event, commit=False, ignore_time_filter=True)
    eg_lines = eg.get_event_lines(session, event, commit=False, ignore_time_filter=True)

    # logger.debug(f"{event} #Lines: Bovada={len(bv_lines)}, BetOnline={len(bo_lines)}, Everygame={len(eg_lines)}")

    matches, no_matches = get_matches(bv_lines, eg_lines)
    # logger.debug(f"Found Matches: {len(matches)} for Bovada<>EveryGame")
    for match_pair in matches:
        if match_pair.profit > 0:
            handle_arb_pair(session, match_pair)

    matches, no_matches = get_matches(bv_lines, bo_lines)
    # logger.debug(f"Found Matches: {len(matches)} for Bovada<>BetOnline")
    for match_pair in matches:
        if match_pair.profit > 0:
            handle_arb_pair(session, match_pair)

    matches, no_matches = get_matches(bo_lines, eg_lines)
    # logger.debug(f"Found Matches: {len(matches)} for BetOnline<>EveryGame")
    for match_pair in matches:
        if match_pair.profit > 0:
            handle_arb_pair(session, match_pair)


def run_once(n_hour_offset: int = 0):
    offset = 0
    try:
        with get_session() as session:
            events = (
                session.query(Event)
                .filter(
                    Event.start_date > dt.datetime.now() + dt.timedelta(hours=n_hour_offset),
                    or_(
                        and_(Event.bovada_link.is_not(None), Event.everygame_link.is_not(None)),
                        and_(Event.bovada_link.is_not(None), Event.betonline_link.is_not(None)),
                        and_(Event.betonline_link.is_not(None), Event.everygame_link.is_not(None)),
                    )
                )
                .order_by(Event.start_date)
                .limit(_BATCH_SIZE).offset(offset).all()
            )
            if not events:
                logger.info("No events found - Restarting.")
                offset = 0
                time.sleep(120)
            else:
                offset += _BATCH_SIZE

            for event in events:
                time.sleep(_SLEEP_TIME)
                search_event(session, event)

    except Exception as e:
        logger.error(f"Error: {e}")


if __name__ == "__main__":
    while True:
        run_once()
