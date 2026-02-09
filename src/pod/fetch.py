"""Fetch recent alerts and save them to DB."""
import datetime as dt
import gc
import resource
import time
import traceback
from typing import List, Union

from sqlalchemy import or_, and_
from sqlalchemy.orm import Session

from src.bet.utils import red, green, yellow
from src.utils.crash_handler import install_crash_handler, heartbeat as crash_heartbeat, log_iteration
from src.book import BOOK_ID_LOGGER_MAP
from src.db import Event, PodAlert, get_session, Team, Line, Bet
from src import pod
from src.bet import amount as bet_amount
from src.utils import async_pool
from src.pod import maps
from src import global_config as conf
import src.book.betonline.scrape
import src.book.betwhale.scrape
import src.book.bovada.scrape
import src.book.everygame.scrape
import src.book.sbetting.scrape
from src.utils import proxy, odds
from src.shadow import betting as shadow_betting

_MEMORY_WARNING_MB = 1500
_MEMORY_CRITICAL_MB = 2500

_MIN_BET_LIMIT_FOR_RERUN = 1250

# Market filters by sport - based on Feb 2026 analysis
# NBA Totals: -50% ROI, Under trap at high edge
# NBA ML/Spread: +43%/+20% ROI
BLOCKED_MARKETS = {
    "Basketball": ["Total"],  # Disable NBA Totals entirely
}

# Under trap filter - high edge Unders are false signals
UNDER_TRAP_MAX_EDGE = 5.0  # Block Unders with > 5% edge


def should_skip_market(alert: PodAlert, line=None) -> bool:
    """Check if this market should be skipped based on filters.
    
    Based on Feb 2026 analysis:
    - NBA Totals: 30.9% WR, -50.2% ROI (AVOID)
    - High-edge Unders: 0% WR at 8%+ edge (TRAP)
    """
    sport_name = {
        1: "Football", 2: "Soccer", 3: "Tennis", 4: "Basketball",
        5: "Hockey", 6: "Volleyball", 7: "Handball", 8: "MMA", 9: "Baseball"
    }.get(alert.sport_id, "Unknown")
    
    # Check blocked markets by sport
    blocked = BLOCKED_MARKETS.get(sport_name, [])
    if alert.market in blocked:
        return True
    
    # Under trap filter - high edge Unders are false signals
    if alert.market == "Total" and alert.outcome == "Under":
        if alert.perc_change and alert.perc_change > UNDER_TRAP_MAX_EDGE:
            pod.logger.info(f"  ⚠️ Skipping high-edge Under trap: {alert.perc_change:.1f}% edge")
            return True
    
    return False

# Cache event names to avoid duplicate bets from async bet placement
EVENT_NAME_CACHE = {}
EVENT_NAME_CACHE_TIME = 5


def does_bet_exist(session: Session, line: Line, alert: PodAlert) -> bool:
    existing_bet = Bet.get_by_line_id(session, line, include_outcome_id=True)
    if existing_bet:
        ev_profit_existing = odds.compute_ev_profit(existing_bet.line.last_odds, existing_bet.alert.no_vig_price)
        ev_profit_new = odds.compute_ev_profit(line.last_odds, alert.no_vig_price)
        BOOK_ID_LOGGER_MAP[line.book_id].info(
            f"➡️➡️ Bet already exists for line {line.outcome_id} "
            f"- Bet ${existing_bet.bet_amount:.2f} @ "
            f"{existing_bet.line.last_odds}/{existing_bet.alert.no_vig_price} ({ev_profit_existing:.2%})"
            f"vs {line.last_odds}/{alert.no_vig_price} ({ev_profit_new:.2%})"
        )
        # Special case for BetWhale Baseball
        if line.book_id == 6 and existing_bet.event.league == "MLB" and ev_profit_new > ev_profit_existing:
            BOOK_ID_LOGGER_MAP[line.book_id].info(
                f"Overriding BetWhale Baseball bet. New EV Profit: {ev_profit_new:.2%} > {ev_profit_existing:.2%}"
            )
            return False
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


def get_alerts(place_bets: bool = False) -> bool:
    """Get recent alerts and save them to db."""
    with get_session() as session:
        last_id = PodAlert.get_last_id(session) or None
        new_alerts = pod.get_alerts(last_id)
        if len(new_alerts) == 0:
            return False
        pod.logger.info(f"Got {len(new_alerts)} new alerts")
        _parse_alerts(new_alerts, session, place_bets)
    return True


def rerun_high_limit_alerts(min_bet_limit=_MIN_BET_LIMIT_FOR_RERUN):
    """Rerun high limit alerts."""
    with get_session() as session:
        new_alerts = PodAlert.get_alerts_by_bet_limit(session, min_bet_limit)
        if len(new_alerts) == 0:
            return False
        new_alerts = new_alerts[:11]
        pod.logger.info(f"Re-running {len(new_alerts)} alerts")
        _parse_alerts(new_alerts, session, place_bets=True)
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

        line_ids.append(line.id)
        alert_ids.append(line_alert.id)
    if len(line_ids) == 0:
        return
    pod.logger.info(f"Placing {len(line_ids)} bets async for book={line.book_id}: {line_ids}, {alert_ids}")
    async_pool.place_bets(line_ids, alert_ids)


def _parse_alerts(new_alerts: Union[List[dict], List[PodAlert]], session: Session, place_bets: bool = False):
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
            
            # Log shadow bets for strategy testing (all alerts, all sports)
            try:
                shadow_ids = shadow_betting.log_shadow_bets(session, new_alert)
                if shadow_ids:
                    pod.logger.info(f"  Logged {len(shadow_ids)} shadow bets")
            except Exception as e:
                pod.logger.error(f"Shadow betting error: {e}")

            # Log v2 prediction for Basketball alerts (always, for monitoring)
            if new_alert.sport_id == 4:  # Basketball
                try:
                    result = shadow_betting.predict_v2_from_alert(new_alert)
                    proba, pred_odds, is_good = result
                    pod.logger.info(
                        f"  ML v2: nba is_good={is_good} "
                        f"pred={proba:.4f} pred_odds={pred_odds}"
                    )
                except Exception as e:
                    pod.logger.debug(f"  ML v2 log failed: {e}")
        else:
            new_alert = alert

        if (
            dt.datetime.utcfromtimestamp(new_alert.game_start_timestamp / 1000)
            < (dt.datetime.utcnow() - dt.timedelta(minutes=15))
        ):
            pod.logger.info(f"Game has already started. Skipping.")
            continue

        # Market filter - skip blocked markets (e.g., NBA Totals)
        if should_skip_market(new_alert):
            pod.logger.info(f"  🚫 Market filtered out: {new_alert.market}")
            continue

        # If the alert.event_name has been run in the last 5s, skip it
        if is_event_name_cached(new_alert.event_name):
            pod.logger.info(f"Event already checked in the last 5s. Skipping.")
            continue

        matches = find_matching_events(session, new_alert)
        for match, score in matches:
            bv_color = green if match.bovada_link else red
            bo_color = green if match.betonline_link else red
            eg_color = green if match.everygame_link else red
            nb_color = green if match.nitro_link else red
            bw_color = green if match.betwhale_link else red
            sb_color = green if match.sbetting_link else red
            info_str = f"[{bv_color('BV')}|{bo_color('BO')}|{eg_color('EG')}|{bw_color('BW')}|{sb_color('SB')}]"
            if conf.Nitro.IS_ACTIVE:
                info_str = info_str[:-1] + f"|{nb_color('NB')}]"
            match_str = match.__repr__()
            if score < 5.1:
                match_str = yellow(match_str)
            if score > conf.MIN_EVENT_MATCH_SCORE:
                pod.logger.info(f"{info_str} {match_str} ({score:.4f}) ")
                for site_name, find_lines_fcn in maps.FIND_LINES_FCN_BY_BOOK.items():
                    try:
                        lines = find_lines_fcn(session, match, new_alert, only_return_profitable=True)
                    except Exception as e:
                        pod.logger.error(red(f"Failed to find lines for {site_name}: {e}"))
                        continue
                    if place_bets and len(lines) > 0:
                        # Do Async bet placement
                        if site_name in conf.ASYNC_BET_BOOKS:
                            _async_place_bets(session, lines, new_alert)
                            continue

                        for line in lines:
                            line_alert = new_alert
                            if isinstance(line, tuple):
                                line, line_alert = line
                            if does_bet_exist(session, line, line_alert):
                                continue
                            session.add(line_alert)
                            session.add(line)
                            session.commit()
                            bet_fcn = maps.BET_FCN_BY_BOOK.get(line.book.name.lower())
                            amount = bet_amount.get_bet_amount(line, line_alert)
                            if amount <= 0:
                                pod.logger.info(f"      $0 bet amount for {line.book.name}. Skipping.")
                                continue
                            if len(lines) > 1:
                                # Reduce bet amount for multiple lines
                                count_market = len([
                                    l[0] for l in lines
                                    if l[0].market == line.market
                                       and l[0].period == line.period
                                ])
                                new_amount = round(amount / max(count_market, 1), 2)
                                pod.logger.info(
                                    f"      Multiple lines. Reducing bet amount from ${amount} -> ${new_amount}"
                                )
                                amount = new_amount

                            if bet_fcn:
                                bet_fcn(
                                    session,
                                    line,
                                    line_alert,
                                    amount=amount,
                                    min_odds=line_alert.no_vig_price + 3,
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


def run(place_bets: bool = False, sleep_time: int = conf.CHECK_ALERT_SECONDS):
    """Run the fetcher with crash handling and logging."""
    # Install crash handler for debugging
    crash_handler = install_crash_handler("gambler_bot")
    
    time_since_auth = time.time()
    time_since_scrape = time.time()
    time_since_sync = time.time()
    time_since_log = time.time() - 120
    time_since_proxy_check = time.time() - 60*60
    
    iteration = 0
    consecutive_errors = 0
    MAX_CONSECUTIVE_ERRORS = 10
    
    while True:
        iteration += 1
        crash_heartbeat()  # Record heartbeat for crash monitoring
        
        try:
            # Proxy keep-alive
            if time.time() - time_since_proxy_check >= conf.Proxy.KEEP_ALIVE_SECONDS:
                time_since_proxy_check = time.time()
                try:
                    proxy.keep_alive()
                except Exception as e:
                    pod.logger.error(red(f"Proxy keep-alive failed: {e}"))
            
            # Auth refresh
            if time.time() - time_since_auth >= conf.RE_AUTH_MINUTES*60:
                time_since_auth = time.time()
                try:
                    if conf.BetOnline.IS_ACTIVE:
                        async_pool.auth("betonline")
                    if conf.SBetting.IS_ACTIVE:
                        async_pool.auth("sbetting")
                    if conf.Nitro.IS_ACTIVE:
                        async_pool.auth("nitro")
                except Exception as e:
                    pod.logger.error(red(f"Auth refresh failed: {e}"))
            
            # Sync transactions
            if time.time() - time_since_sync >= conf.RE_SYNC_MINUTES*60:
                time_since_sync = time.time()
                try:
                    if conf.Bovada.IS_ACTIVE:
                        async_pool.scrape(src.book.bovada.SITE_NAME.lower(), all_sports=False)
                        try:
                            src.book.bovada.txn_history.validate(n_pages=1, verbose=False)
                        except Exception:
                            pass
                    for site, auth_fcn in maps.SITE_SCRAPE_FCN.items():
                        async_pool.sync(site.lower())
                except Exception as e:
                    pod.logger.error(red(f"Sync failed: {e}"))
            
            # Scrape all books
            if time.time() - time_since_scrape >= conf.RE_SCRAPE_MINUTES*60:
                time_since_scrape = time.time()
                try:
                    if conf.BetWhale.IS_ACTIVE:
                        async_pool.scrape(src.book.betwhale.SITE_NAME.lower(), all_sports=True)
                    if conf.Nitro.IS_ACTIVE:
                        async_pool.scrape(src.book.nitro.SITE_NAME.lower(), all_sports=True)
                    if conf.EveryGame.IS_ACTIVE:
                        async_pool.scrape(src.book.everygame.SITE_NAME.lower(), all_sports=True)
                    if conf.BetOnline.IS_ACTIVE:
                        async_pool.scrape(src.book.betonline.SITE_NAME.lower(), all_sports=True)
                    if conf.SBetting.IS_ACTIVE:
                        async_pool.scrape(src.book.sbetting.SITE_NAME.lower(), all_sports=True)
                    if conf.Bovada.IS_ACTIVE:
                        async_pool.scrape(src.book.bovada.SITE_NAME.lower(), all_sports=True)
                except Exception as e:
                    pod.logger.error(red(f"Scrape failed: {e}"))
            
            # Main alert processing
            try:
                if get_alerts(place_bets):
                    time_since_log = time.time()
                consecutive_errors = 0  # Reset on success
            except Exception as e:
                consecutive_errors += 1
                pod.logger.error(red(f"Failed to get alerts (error {consecutive_errors}/{MAX_CONSECUTIVE_ERRORS}): {e}"))
                pod.logger.error(red(f"Traceback: {traceback.format_exc()}"))
                
                if consecutive_errors >= MAX_CONSECUTIVE_ERRORS:
                    pod.logger.error(red(f"Too many consecutive errors, exiting..."))
                    raise RuntimeError(f"Max consecutive errors ({MAX_CONSECUTIVE_ERRORS}) reached")
            
            # Periodic status log
            if time.time() - time_since_log >= conf.CLI_PRINT_MINUTES*60:
                pod.logger.info(f"Still running... (iteration {iteration})")
                log_iteration(f"alerts_ok, consecutive_errors={consecutive_errors}")
                time_since_log = time.time()
                try:
                    rerun_high_limit_alerts()
                except Exception as e:
                    pod.logger.error(red(f"Failed to rerun high limit alerts: {e}"))

            # Resource monitoring - subprocess count every 10 iterations
            if iteration % 10 == 0:
                active = async_pool.get_active_count()
                if active > 0:
                    pod.logger.info(f"Active subprocesses: {active}")

            # Memory check every 50 iterations (~2.5 min)
            if iteration % 50 == 0:
                try:
                    usage = resource.getrusage(resource.RUSAGE_SELF)
                    mem_mb = usage.ru_maxrss / (1024 * 1024)  # macOS returns bytes
                    if mem_mb > _MEMORY_CRITICAL_MB:
                        pod.logger.error(
                            red(f"CRITICAL: Memory {mem_mb:.0f}MB > {_MEMORY_CRITICAL_MB}MB. "
                                f"Forcing GC + subprocess cleanup + browser recycle.")
                        )
                        gc.collect()
                        async_pool.cleanup_all()
                        from src.bet import browsers
                        browsers.shutdown()
                    elif mem_mb > _MEMORY_WARNING_MB:
                        pod.logger.warning(
                            f"Memory warning: {mem_mb:.0f}MB > {_MEMORY_WARNING_MB}MB"
                        )
                        gc.collect()
                except Exception as e:
                    pod.logger.debug(f"Memory check failed: {e}")

            time.sleep(sleep_time)
            
        except KeyboardInterrupt:
            pod.logger.info("Keyboard interrupt received, shutting down...")
            break
        except Exception as e:
            # Catch any unexpected exception in the main loop
            pod.logger.error(red(f"UNEXPECTED ERROR in main loop: {e}"))
            pod.logger.error(red(f"Full traceback:\n{traceback.format_exc()}"))
            # Log to crash file
            with open("/tmp/gambler_crash.log", "a") as f:
                f.write(f"[{dt.datetime.now()}] MAIN LOOP CRASH: {e}\n")
                f.write(traceback.format_exc())
                f.write("\n")
            raise  # Re-raise to trigger crash handler


if __name__ == "__main__":
    run(place_bets=True)
