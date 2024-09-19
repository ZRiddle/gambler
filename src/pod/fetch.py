"""Fetch recent alerts and save them to DB."""
import asyncio
import datetime as dt
import functools
import time
from contextlib import nullcontext
from typing import List, Union, Optional

from sqlalchemy import or_, and_
from sqlalchemy.orm import Session
import threading

from src.bet.utils import red, green, yellow
from src.book import BOOK_ID_LOGGER_MAP
from src.db import Event, PodAlert, get_session, Team, Line, Bet, Book
from src import pod, bet_amount, async_fcns
from src.pod import maps
from src import global_config as conf
import src.book.betonline.scrape
from src.book.betwhale.ws import core as betwhale_ws
import src.book.bovada.scrape
import src.book.everygame.scrape
import src.book.sbetting.scrape
from src.utils import proxy, odds
import nest_asyncio
nest_asyncio.apply()

_MIN_BET_LIMIT_FOR_RERUN = 1250

# Cache event names to avoid duplicate bets from async bet placement
EVENT_NAME_CACHE = {}
EVENT_NAME_CACHE_TIME = 10


_MAX_ACCOUNT_ID_LOOKUP = {
    1: conf.Bovada.ACCOUNT_ID,
    3: conf.BetOnline.ACCOUNT_ID,
    4: conf.EveryGame.ACCOUNT_ID,
    5: conf.Nitro.ACCOUNT_ID,
    6: conf.BetWhale.ACCOUNT_ID,
    7: conf.SBetting.ACCOUNT_ID,
}


def _thread_fn(fn):
    t = threading.Thread(target=lambda: asyncio.run(fn))
    t.daemon = True
    t.start()


def _init_data_files():
    """Create data/matches.txt and data/markets.txt if they don't exist."""
    with open("data/matches.txt", "a") as f:
        pass
    with open("data/markets.txt", "a") as f:
        pass


def _log_close_match(match: Event, alert: PodAlert):
    """Log close match to data/matches.txt."""
    with open("data/matches.txt", "a") as f:
        f.write(f"\n{alert.__repr__()}\n")
        f.write(f"{match.__repr__()}\n")


def _copy_betonline_line_to_sbetting(session: Session, line: Line) -> Line:
    new_line = Line(
        book_id=7,
        event_id=line.event_id,
        period=line.period,
        market=line.market,
        name=line.name,
        has_draw_line=line.has_draw_line,
        outcome_id=line.outcome_id,
        game_id=line.game_id,
        price_id=line.price_id,
        last_odds=line.last_odds,
        value=line.value,
    )
    new_line.book = Book.get_by_name(session, "SBetting")
    new_line.event = line.event
    return new_line


def does_bet_exist(session: Session, line: Line, alert: PodAlert, account_id: int = None) -> bool:
    if account_id is None:
        account_id = _MAX_ACCOUNT_ID_LOOKUP.get(line.book_id, 0)
    existing_bet = Bet.get_by_line_id(session, line, include_outcome_id=True, account_id=account_id)
    if existing_bet:
        ev_profit_existing = odds.compute_ev_profit(existing_bet.line.last_odds, existing_bet.alert.no_vig_price)
        ev_profit_new = odds.compute_ev_profit(line.last_odds, alert.no_vig_price)
        BOOK_ID_LOGGER_MAP[line.book_id].info(
            f"➡️➡️ Bet already exists for line {line.game_id}-{line.outcome_id} "
            f"- Bet ${existing_bet.bet_amount:.2f} @ "
            f"{existing_bet.line.last_odds}/{existing_bet.alert.no_vig_price} ({ev_profit_existing:.2%})"
            f"vs {line.last_odds}/{alert.no_vig_price} ({ev_profit_new:.2%})"
        )
        return True
    return False


def is_event_name_cached(event_name: str) -> bool:
    """Check if event name is cached within the last 5s.

    Clear out old cache entries.
    """
    global EVENT_NAME_CACHE
    now = dt.datetime.utcnow()
    to_delete = []
    for name, timestamp in EVENT_NAME_CACHE.items():
        if (now - timestamp).seconds > EVENT_NAME_CACHE_TIME:
            to_delete.append(name)
    for name in to_delete:
        del EVENT_NAME_CACHE[name]
    if event_name in EVENT_NAME_CACHE:
        return True
    EVENT_NAME_CACHE[event_name] = now
    return False


async def get_alerts(place_bets: bool = False) -> bool:
    """Get recent alerts and save them to db."""
    with get_session() as session:
        last_id = PodAlert.get_last_id(session) or None
        new_alerts = pod.get_alerts(last_id)
        if len(new_alerts) == 0:
            return False
        pod.logger.info(f"Got {len(new_alerts)} new alerts")
        await _parse_alerts(new_alerts, session, place_bets)
    return True


async def rerun_high_limit_alerts(min_bet_limit=_MIN_BET_LIMIT_FOR_RERUN):
    """Rerun high limit alerts."""
    with get_session() as session:
        new_alerts = PodAlert.get_alerts_by_bet_limit(session, min_bet_limit)
        if len(new_alerts) == 0:
            return False
        new_alerts = new_alerts[:11]
        pod.logger.info(f"Re-running {len(new_alerts)} alerts")
        await _parse_alerts(new_alerts, session, place_bets=True)
    return True


def _async_place_bets(session: Session, lines: List[Union[Line, tuple[Line, PodAlert]]], alert: PodAlert):
    """Place bets asynchronously."""
    line_ids = []
    alert_ids = []

    for line in lines:
        line_alert = alert
        if isinstance(line, tuple):
            line, line_alert = line
        if does_bet_exist(session, line, line_alert):
            continue
        session.add(line_alert)
        session.add(line)
        session.commit()
        session.refresh(line)
        session.refresh(line_alert)
        if line.book_id in [3, 7]:
            pod.logger.info(f"Placing 1 bet(s) async for book={line.book_id}: {[line.id]}, {[line_alert.id]}")
            async_fcns.place_bets([line.id], [line_alert.id])
        else:
            line_ids.append(line.id)
            alert_ids.append(line_alert.id)
    if len(line_ids) == 0:
        return
    pod.logger.info(f"Placing {len(line_ids)} bet(s) async for book={line.book_id}: {line_ids}, {alert_ids}")
    async_fcns.place_bets(line_ids, alert_ids)


async def _parse_alerts(new_alerts: Union[List[dict], List[PodAlert]], session: Session, place_bets: bool = False):
    for alert in new_alerts:
        if isinstance(alert, dict):
            alert_id = alert["id"]
            if PodAlert.get_by_id(session, alert_id):
                pod.logger.info(f"Alert {alert_id} already exists")
                continue
            new_alert = PodAlert.create_from_dict(session, alert)
            if not new_alert:
                continue  # Skip test alerts
            if conf.Nitro.IS_ACTIVE:
                pod.logger.info(f"Saving new alert    {new_alert}")
            else:
                pod.logger.info(f"Saving new alert {new_alert}")
        else:
            new_alert = alert

        if (
            dt.datetime.utcfromtimestamp(new_alert.game_start_timestamp / 1000)
            < (dt.datetime.utcnow() - dt.timedelta(minutes=15))
        ):
            pod.logger.info(f"Game has already started. Skipping.")
            continue

        # If the alert.event_name has been run in the last 5s, skip it
        if is_event_name_cached(new_alert.event_name):
            pod.logger.info(f"Event already checked in the last {EVENT_NAME_CACHE_TIME}s. Skipping.")
            continue

        matches = find_matching_events(session, new_alert)
        for match, score in matches:
            bv_color = green if match.bovada_link else red
            bo_color = green if match.betonline_link else red
            eg_color = green if match.everygame_link else red
            nb_color = green if match.nitro_link else red
            bw_color = green if match.betwhale_link else red
            sb_color = green if match.sbetting_link else red
            info_str = f"[{bv_color('BV')}|{bo_color('BO')}|{bw_color('BW')}|{sb_color('SB')}"
            if conf.EveryGame.IS_ACTIVE:
                info_str = info_str[:-1] + f"|{eg_color('EG')}"
            if conf.Nitro.IS_ACTIVE:
                info_str = info_str[:-1] + f"|{nb_color('NB')}"
            info_str += "]"
            match_str = match.__repr__()
            if score < 5.1:
                match_str = yellow(match_str)
                if score > conf.MIN_EVENT_MATCH_SCORE:
                    _log_close_match(match, new_alert)
            if score > conf.MIN_EVENT_MATCH_SCORE:
                pod.logger.info(f"{info_str}    {match_str} ({score:.4f}) ")
                for site_name, find_lines_fcn in maps.FIND_LINES_FCN_BY_BOOK.items():
                    # print(f"Threading lines and bets for: {site_name}")
                    await run_matches_for_book(
                        session,
                        site_name,
                        find_lines_fcn,
                        match,
                        new_alert,
                        place_bets,
                    )


async def run_matches_for_book(
    session,
    site_name,
    find_lines_fcn,
    match,
    new_alert,
    place_bets,
):
    # try:
    lines = await find_lines_fcn(session, match, new_alert, only_return_profitable=True)
    # except Exception as e:
    #     pod.logger.error(red(f"Failed to find lines for {site_name}: {e}"))
    #     return
    if place_bets and len(lines) > 0:
        # Add Sbetting lines to BetOnline list
        if site_name == "betonline" and conf.SBetting.IS_BETTING_ACTIVE:
            sb_lines = [(_copy_betonline_line_to_sbetting(session, l[0]), l[1]) for l in lines]
            lines = sb_lines + lines
        # Do Async bet placement
        if site_name in conf.ASYNC_BET_BOOKS:
            _async_place_bets(session, lines, new_alert)
            return
        for line in lines:
            line_alert = new_alert
            if isinstance(line, tuple):
                line, line_alert = line
            if does_bet_exist(session, line, line_alert):
                continue
            session.add(line_alert)
            session.add(line)
            session.commit()
            session.refresh(line_alert)
            session.refresh(line)
            session.refresh(match)
            bet_fcn = maps.BET_FCN_BY_BOOK.get(line.book.name.lower())
            amount = bet_amount.get_bet_amount(line, line_alert)
            if amount <= 0:
                pod.logger.info(f"      $0 bet amount for {line.book.name}. Skipping.")
                continue
            if len(lines) > 1:
                # Reduce bet amount for multiple lines
                count_market = len(
                    [
                        l[0] for l in lines
                        if l[0].market == line.market
                           and l[0].period == line.period
                    ]
                )
                new_amount = round(amount / max(count_market - 2, 1), 2)
                pod.logger.info(
                    f"      Multiple lines. Reducing bet amount from ${amount} -> ${new_amount}"
                )
                amount = new_amount

            if bet_fcn:
                await bet_fcn(
                    session,
                    line,
                    line_alert,
                    amount=amount,
                    min_odds=line_alert.no_vig_price + 2,
                )
            else:
                pod.logger.info(f"  - No bet function for {line.book.name}")


def find_matching_events(session: Session, alert: PodAlert) -> List[tuple[Event, float]]:
    """Find matching event for alert."""
    home, away = alert.event_name.split(" vs ")
    team1 = session.query(Team).filter(
        Team.name == home,
        Team.sport_id==alert.sport_id
    ).first()
    team2 = session.query(Team).filter(
        Team.name == away,
        Team.sport_id==alert.sport_id
    ).first()
    team1_id = team1.id if team1 else None
    team2_id = team2.id if team2 else None
    team1_name = team1.name if team1 else "_NA_"
    team2_name = team2.name if team2 else "_NA_"

    matches = (
        session.query(Event).filter(
            and_(
                # Match sport
                Event.sport_id == alert.sport_id,
                # Match at least 1 team
                or_(
                    Event.team1_id == team1_id,
                    Event.team2_id == team2_id,
                    Event.team1_id == team2_id,
                    Event.team2_id == team1_id,
                ),
                Event.start_date > dt.datetime.utcnow() - dt.timedelta(minutes=30),
            )
        ).all()
    )

    scores = []
    for match in matches:
        score = score_match(match, alert, team1_name, team2_name)
        scores.append(score)
    return [(m, s) for m, s in zip(matches, scores)]


def score_match(match: Event, alert: PodAlert, team1_name: str, team2_name: str) -> float:
    """Score a match."""
    if match.team1_id == match.team2_id or team1_name == team2_name:
        return 0
    home, away = match.name.split(" vs ")
    score = 0
    # If it starts at the same time then +2
    # within 2h
    if abs(match.start_date.replace(tzinfo=dt.timezone.utc).timestamp() - alert.game_start_timestamp/1000) <= 75*60:
        score += 2.1
    # Score based on home team
    if home.lower() == team1_name.lower() or home.lower() == team2_name.lower():
        #print(home.lower(), "|", team1_name.lower(), team2_name.lower())
        score += 1.01
    elif (
        home.lower() in team1_name.lower() or
        team1_name.lower() in home.lower() or
        home.lower() in team2_name.lower() or
        team2_name.lower() in home.lower()
    ):
        score += 0.5
    # Score based on away team
    if away.lower() == team1_name.lower() or away.lower() == team2_name.lower():
        #print(away.lower(), "|", team1_name.lower(), team2_name.lower())
        score += 1.001
    elif (
        away.lower() in team1_name.lower() or
        team1_name.lower() in away.lower() or
        away.lower() in team2_name.lower() or
        team2_name.lower() in away.lower()
    ):
        score += 0.5
    # Score based on league
    alert_league = alert.league.lower() if alert.league else "NA_ALERT_LEAGUE"
    match_league = match.league.lower() if match.league else "NA_MATCH_LEAGUE"
    if alert_league == match_league:
        score += 1.0001
    elif alert_league in match_league or match_league in alert_league:
        score += 0.9002

    return score


async def place_betwhale_bets(
    betwhale_ws_list: List[betwhale_ws.BetWhaleWebSocket],
    session: Session,
    line: Line,
    alert: PodAlert,
    amount: float = 1.0,
    force: bool = False,
    **kwargs,
) -> None:
    """Place a bet for each BetWhale account."""
    for bw_ws in betwhale_ws_list:
        await bw_ws.place_bet(session, line, alert, amount, force, **kwargs)


async def sync_betwhale_accounts(bw_ws_list: List[betwhale_ws.BetWhaleWebSocket]):
    """Sync BetWhale accounts."""
    for bw_ws in bw_ws_list:
        await bw_ws.update_bets_from_txns()


async def run(place_bets: bool = False, sleep_time: int = conf.CHECK_ALERT_SECONDS):
    """Run the fetcher."""
    _init_data_files()
    time_since_auth = time.time()  # - conf.RE_SCRAPE_MINUTES*60
    time_since_scrape = time.time() # - conf.RE_SCRAPE_MINUTES*60
    time_since_sync = time.time()
    time_since_log = time.time() - 120
    time_since_proxy_check = time.time() - 60*60

    # async with betwhale_ws.BetWhaleWebSocket(
    #     account_id=conf.BetWhale.ACCOUNT_ID
    # ) if conf.BetWhale.IS_ACTIVE else nullcontext() as bw_ws:
    bw_ws_list = [
        await betwhale_ws.BetWhaleWebSocket(account_id=acc_id).__aenter__()
        for acc_id in conf.BETWHALE_CONFIGS.keys()
    ]
    if conf.BetWhale.IS_ACTIVE:
        # Setup BetWhale if active
        # Update the maps with the BetWhale functions
        maps.SITE_SCRAPE_FCN["betwhale"] = bw_ws_list[0].scrape_games
        maps.SITE_SYNC_FCN["betwhale"] = functools.partial(sync_betwhale_accounts, bw_ws_list)
        maps.BET_FCN_BY_BOOK["betwhale"] = functools.partial(place_betwhale_bets, bw_ws_list)
        maps.BET_FCN_BY_BOOK_ID[6] = functools.partial(place_betwhale_bets, bw_ws_list)
        maps.FIND_LINES_FCN_BY_BOOK["betwhale"] = bw_ws_list[0].find_event_lines
        maps.MAX_BET_AMOUNT_FCN_BY_BOOK["betwhale"] = None  # bw_ws_list[0].get_max_bet_amount
    while True:
        if conf.BetWhale.IS_ACTIVE:
            for bw_ws in bw_ws_list:
                try:
                    await bw_ws.handle_all_messages()
                except Exception as e:
                    pod.logger.error(red(f"BetWhale-{bw_ws.account_id} Failed to handle messages: {e}"))
        if time.time() - time_since_proxy_check >= conf.PROXY_KEEP_ALIVE_SECONDS:
            time_since_proxy_check = time.time()
            await proxy.keep_alive()
        if time.time() - time_since_auth >= conf.RE_AUTH_MINUTES*60:
            time_since_auth = time.time()
            # Force refresh on these every 5 minutes,
            # so they don't have to re-auth when placing bets.
            if conf.BetOnline.IS_ACTIVE:
                await maps.SITE_AUTH_FCN["betonline"](force=True)
            if conf.SBetting.IS_ACTIVE:
                await maps.SITE_AUTH_FCN["sbetting"](force=True)
        if time.time() - time_since_sync >= conf.RE_SYNC_MINUTES*60:
            time_since_sync = time.time()
            # Refresh bovada because they change the URL if the game time changes.
            # Which happens A LOT in Tennis.
            if conf.Bovada.IS_ACTIVE:
                _thread_fn(src.book.bovada.scrape.scrape_lines(all_sports=False))
                try:
                    _thread_fn(src.book.bovada.txn_history.validate(n_pages=1, verbose=False))
                except:
                    pass
            # Sync transactions for active books
            for site, sync_fn in maps.SITE_SYNC_FCN.items():
                await sync_fn()
        if time.time() - time_since_scrape >= conf.RE_SCRAPE_MINUTES*60:
            time_since_scrape = time.time()
            if len(bw_ws_list) > 0:
                await bw_ws_list[0].scrape_games()
            if conf.EveryGame.IS_ACTIVE:
                async_fcns.scrape(src.book.everygame.SITE_NAME.lower())
            if conf.BetOnline.IS_ACTIVE:
                async_fcns.scrape(src.book.betonline.SITE_NAME.lower())
            if conf.Bovada.IS_ACTIVE:
                async_fcns.scrape(src.book.bovada.SITE_NAME.lower())

        # try:
        if await get_alerts(place_bets):
            time_since_log = time.time()
        # except Exception as e:
        #     pod.logger.error(red(f"Failed to get alerts: {e}"))
        if time.time() - time_since_log >= conf.CLI_PRINT_MINUTES*60:
            pod.logger.info("Still running...")
            time_since_log = time.time()
            # try:
            await rerun_high_limit_alerts()
            # except Exception as e:
            #     pod.logger.error(red(f"Failed to rerun high limit alerts: {e}"))

        await asyncio.sleep(sleep_time)


if __name__ == "__main__":
    asyncio.get_event_loop().run_until_complete(run(place_bets=True))
