"""Find Arb lines and place bets."""
import asyncio
import datetime as dt
import time
import warnings

from sqlalchemy import exc as sa_exc
from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from src import global_config as conf
from src.bet.utils import red
from src.db import get_session, Event, PodAlert, Sport
from src.pod import maps, fetch
from src.book.bovada import scrape as bv
from src.book.betonline import scrape as bo
from src.book.nitro import scrape as nb
# from src.book.betwhale import scrape as bw
from src.book.everygame import scrape as eg
from src.book.sbetting import scrape as sb

from src.match_bet.core import *

warnings.simplefilter("ignore", category=sa_exc.SAWarning)

_BATCH_SIZE = 1000
_SLEEP_TIME = 0.03
_PLACE_BETS = False
_IGNORE_TEAM_TO_SCORE_ARBS = True
MIN_PROFIT = -0.01


async def handle_arb_pair(session: Session, match_pair: MatchPair, max_bet: bool = False) -> bool:
    match_pair.log()
    max_bet1, max_bet2 = await compute_max_bet_amounts(match_pair)
    if _PLACE_BETS or max_bet:
        session.add(match_pair.line1)
        session.add(match_pair.line2)
        session.commit()
        session.refresh(match_pair.line1)
        session.refresh(match_pair.line2)

        bet_fcn1 = maps.BET_FCN_BY_BOOK[match_pair.line1.book.name.lower()]
        bet_fcn2 = maps.BET_FCN_BY_BOOK[match_pair.line2.book.name.lower()]
        amount1 = amount2 = 1  # = match_pair.get_bet_amounts(mult=100*match_pair.profit)

        if max_bet:
            amount1 = max_bet1
            amount2 = max_bet2

        if amount1 > max_bet1 or amount2 > max_bet2:
            logger.info(f"Bet amounts too high. {amount1} -> {max_bet1}, {amount2} -> {max_bet2}. Reducing to max")
            amount1 = max_bet1
            amount2 = max_bet2

        if amount1 == 0 or amount2 == 0:
            logger.info(f"Bet amounts too low. {max_bet1}, {max_bet2}. Skipping.")
            return False

        bet1 = bet_fcn1(session, match_pair.line1, amount=amount1, force=max_bet)
        if not bet1 or bet1.status in ["FAIL", "REQUEST_FAILED"]:
            logger.info(f"Bet1 failed: {bet1}. Not placing bet2")
            return False
        # Always force bet2 because bet1 already succeeded
        bet2 = bet_fcn2(session, match_pair.line2, amount=amount2, force=True)
        if not bet2 or bet2.status in ["FAIL", "REQUEST_FAILED"]:
            logger.info(f"Bet2 failed: {bet2}")
            return False
        return True


async def compute_max_bet_amounts(match_pair: MatchPair) -> (float, float):
    """Get the max bet amounts"""
    site1 = match_pair.line1.book.name.lower()
    site2 = match_pair.line2.book.name.lower()
    max_bet1, _ = maps.MAX_BET_AMOUNT_FCN_BY_BOOK[site1](match_pair.line1)
    max_bet2, _ = maps.MAX_BET_AMOUNT_FCN_BY_BOOK[site2](match_pair.line2)

    # Balance bets for arb
    bet1 = round(max_bet2 * match_pair.perc1/match_pair.perc2, 2)
    bet2 = round(max_bet1 * match_pair.perc2/match_pair.perc1, 2)
    logger.info(f"bet1 {max_bet1}, bet2 {bet2}")
    logger.info(f"bet1 {bet1}, bet2 {max_bet2}")
    if bet1 > max_bet1:
            return max_bet1, bet2
    return bet1, max_bet2



async def search_event(session: Session, event: Event, max_bet: bool = False, verbose: bool = False) -> List[MatchPair]:
    """Search event for arb opportunities."""
    pos_ev_pairs = []
    bv_color = green if event.bovada_link else red
    bo_color = green if event.betonline_link else red
    eg_color = green if event.everygame_link else red
    nb_color = green if event.nitro_link else red
    bw_color = green if event.betwhale_link else red
    sb_color = green if event.sbetting_link else red
    info_str = f"[{bv_color('BV')}|{bo_color('BO')}|{eg_color('EG')}|{bw_color('BW')}|{sb_color('SB')}|{nb_color('NB')}]"
    logger.info(f"Searching Event: {info_str} {event}")

    line_list = [
        # bw.get_event_lines(
        #     session, event, commit=False, ignore_time_filter=True, all_lines=True,
        # ),
        sb.get_event_lines(
            session, event, commit=False, ignore_time_filter=True, all_lines=True,
        ),
        bo.get_event_lines(
            session, event, commit=False, ignore_time_filter=True, all_lines=True,
        ),
        eg.get_event_lines(
            session, event, commit=False, ignore_time_filter=True, all_lines=True,
        ),
    ]
    if conf.Bovada.IS_ACTIVE and conf.Bovada.IS_BETTING_ACTIVE:
        line_list.append(bv.get_event_lines(
            session, event, commit=False, ignore_time_filter=True, all_lines=True,
        ))
    if conf.Nitro.IS_ACTIVE and conf.Nitro.IS_BETTING_ACTIVE:
        line_list.append(nb.get_event_lines(
            session, event, commit=False, ignore_time_filter=True, all_lines=True,
        ))
    for i in range(len(line_list)):
        for j in range(i+1, len(line_list)):
            if i == j:
                continue
            matches, no_matches = get_matches(line_list[i], line_list[j])
            for match_pair in matches:
                if (
                    _IGNORE_TEAM_TO_SCORE_ARBS and
                    match_pair.profit <= 0.15 and
                    match_pair.line1.market in [const.Market.TEAM_TO_SCORE_LAST, const.Market.TEAM_TO_SCORE_FIRST]
                ):
                    continue
                if verbose:
                    print()
                    match_pair.log()
                if match_pair.profit >= MIN_PROFIT:
                    success = await handle_arb_pair(session, match_pair, max_bet=max_bet)
                    pos_ev_pairs.append(match_pair)

    return pos_ev_pairs


async def run_once(
    n_hour_offset: int = 5,
    match_string: Optional[str] = None,
    max_bet: bool = False,
    print_matches: bool = True,
    verbose: bool = False,
):
    conf.BetWhale.MAX_BET = 250
    offset = 0
    with get_session() as session:
        qry = (
            session.query(Event)
            .join(Sport, Event.sport_id == Sport.id)
            .filter(
                Event.start_date > dt.datetime.utcnow() - dt.timedelta(minutes=n_hour_offset),
                or_(
                    # and_(Event.bovada_link.is_not(None), Event.everygame_link.is_not(None)),
                    # and_(Event.bovada_link.is_not(None), Event.betonline_link.is_not(None)),
                    # and_(Event.bovada_link.is_not(None), Event.betwhale_link.is_not(None)),

                    and_(Event.betonline_link.is_not(None), Event.everygame_link.is_not(None)),
                    and_(Event.betonline_link.is_not(None), Event.betwhale_link.is_not(None)),
                    and_(Event.everygame_link.is_not(None), Event.betwhale_link.is_not(None)),
                    # Assume betonline and sbetting are the same
                    # and_(Event.sbetting_link.is_not(None), Event.betonline_link.is_not(None)),
                ),
                # Event.start_date > '2024-03-27 16:00:00'
                # Event.sport_id > 12,  # TODO - Keep commented out
            )
        )
        if match_string:
            qry = qry.filter(
                or_(
                    Event.name.ilike(f"%{match_string}%"),
                    Sport.name.ilike(f"%{match_string}%"),
                    Sport.id == match_string,
                )
            )

        events = (
            qry
            .order_by(Event.start_date)
            .limit(_BATCH_SIZE)
            .offset(offset)
            .all()
        )
        if not events:
            logger.info("No more events found.")
            return
        else:
            offset += _BATCH_SIZE

        # logger.info(red(f"Ignoring BetOnline!!!"))
        pos_ev_matches = []
        for event in events:
            time.sleep(_SLEEP_TIME)
            pos_ev_matches.extend(await search_event(session, event, max_bet=max_bet, verbose=verbose))

        if print_matches:
            print("")
            print("="*80)
            for match_pair in pos_ev_matches:
                match_pair.log()


async def monitor_alerts(limit_alerts: int = 100):
    """Get recent alerts, find matching events, and monitor for arb opportunities."""
    events_to_monitor = set()
    with get_session() as session:
        # Get last N alerts
        alerts = PodAlert.get_recent_alerts(session, limit=limit_alerts)
        for alert in alerts:
            matches = fetch.find_matching_events(session, alert)
            for event, score in matches:
                if score > conf.MIN_EVENT_MATCH_SCORE:
                    events_to_monitor.add(event)
        for event in events_to_monitor:
            try:
                await search_event(session, event)
            except Exception as e:
                logger.error(f"Failed to search event: {event}: {e}")


if __name__ == "__main__":
    asyncio.get_event_loop().run_until_complete(run_once())
