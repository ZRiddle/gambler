"""Cli entry point for everything."""
import asyncio
import datetime as dt
import time

import caffeine
import typer

from rich import print

from src.book.betwhale.ws.core import TimeoutException
from src.utils.gm_logging import setup_logging
from src.utils.config import Config
from src.bet import browsers

from src import db, global_config as conf, bet_amount
from src.book.bovada import core as bv
from src.book.betwhale import core as bw
from src.book.betwhale.ws import core as bw_ws
from src.book.everygame import core as eg
from src.db.cleanup import find_similar_teams
from src.match_bet import arb
from src.report import stats
from src.pod import fetch as pod
from src.pod import maps, logger as pod_logger
from src.utils.mapping_helper import add_special_team_mapping, add_league_mapping
from src.utils.proxy import SmartProxy
from src.bet.utils import red, yellow

config = Config("../config.toml").get_config()
logger = setup_logging()

app = typer.Typer(rich_markup_mode="rich", no_args_is_help=True)
config_cmd = typer.Typer(rich_markup_mode="rich", no_args_is_help=True)
db_cmd = typer.Typer(rich_markup_mode="rich", no_args_is_help=True)

app.add_typer(config_cmd, name="config", help="Configure settings in the config file.", rich_help_panel="Utils and Configs")
app.add_typer(db_cmd, name="db", help="Database commands.", rich_help_panel="Utils and Configs")


@app.command("auth", rich_help_panel="Utils and Configs")
def auth(site: str = typer.Option(None, "--site", "-s", help="The site to sync.")):
    """Authenticate to various sites."""
    if site:
        auth_fcn = maps.SITE_AUTH_FCN[site.strip().lower()]
        asyncio.get_event_loop().run_until_complete(auth_fcn(force=True))
    else:
        for site, auth_fcn in maps.SITE_AUTH_FCN.items():
            asyncio.get_event_loop().run_until_complete(auth_fcn())


@app.command("run", rich_help_panel="Main Commands")
def run(no_bet: bool = typer.Option(False, "--no-bet", "-b", help="Whether to place bets.")):
    """Run the main loop."""
    # asyncio.get_event_loop().run_until_complete(pod.run(place_bets=not no_bet))

    try:
        caffeine.on(display=False)
        while True:
            try:
                asyncio.get_event_loop().run_until_complete(pod.run(place_bets=not no_bet))
            except KeyboardInterrupt:
                caffeine.off()
                break
            except Exception as e:
                try:
                    logger.error(red(f"[Main] loop: {e}"))
                    time.sleep(10)
                except Exception as e:
                    logger.error(yellow(f"[Main] caught 2nd on sleep exception: {e}"))
                    time.sleep(1)

    except KeyboardInterrupt:
        caffeine.off()


@app.command("sync", rich_help_panel="Main Commands")
def sync(
    site: str = typer.Option(None, "--site", "-s", help="The site to scrape."),
    number: int = typer.Option(3, "--number", "-n", help="Number of pages to search through.")
):
    """Sync txns."""
    if site:
        sync_fcn = maps.SITE_SYNC_FCN[site.strip().lower()]
        asyncio.get_event_loop().run_until_complete(sync_fcn(n_pages=number))
    else:
        for site, sync_fcn in maps.SITE_SYNC_FCN.items():
            asyncio.get_event_loop().run_until_complete(sync_fcn(n_pages=number))


@app.command("bal", rich_help_panel="Metrics and Stats")
def balance():
    """Get the balance."""
    for site, balance_fcn in maps.BALANCE_FCN_BY_BOOK.items():
        _ = asyncio.get_event_loop().run_until_complete(balance_fcn(log=True))


@app.command("scrape", rich_help_panel="Main Commands")
def scrape(
    site: str = typer.Option(None, "--site", "-s", help="The site to scrape."),
    all_sports: bool = typer.Option(False, "--all-sports", "-a", help="Scrape all sports?."),
):
    """Scrape the site."""
    if site:
        if site == "betwhale":
            asyncio.get_event_loop().run_until_complete(bw_ws.scrape_all_games())
        else:
            scrape_fcn = maps.SITE_SCRAPE_FCN[site.strip().lower()]
            asyncio.get_event_loop().run_until_complete(scrape_fcn(all_sports=all_sports))
    else:
        for site, fcn in maps.SITE_SCRAPE_FCN.items():
            asyncio.get_event_loop().run_until_complete(fcn(all_sports=all_sports))


@app.command("arb", rich_help_panel="Main Commands")
def run_arb(
    all_events: bool = typer.Option(True, "--all-events", "-a", help="Run on all events."),
    forever: bool = typer.Option(False, "--forever", "-f", help="Run forever."),
    limit_alerts: int = typer.Option(1000, "--limit-alerts", "-l", help="# of previous alerts to search events for."),
    match_string: str = typer.Option(None, "--match-string", "-m", help="Run forever."),
    max_bet: bool = typer.Option(False, "--max-bet", "-b", help="Bet the max amount possible."),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Print everything.")
):
    """Search events for arb opportunities."""
    while True:
        if all_events:
            arb.run_once(match_string=match_string, max_bet=max_bet, verbose=verbose)
        else:
            arb.monitor_alerts(limit_alerts=limit_alerts)
        if not forever:
            break


@app.command("stats", rich_help_panel="Metrics and Stats")
def bet_stats(
    daily: bool = typer.Option(False, "--daily", "-d", help="Whether to run daily stats."),
    n_pages: int = typer.Option(1, "--n-pages", "-n", help="The number of pages to scrape."),
    no_sync: bool = typer.Option(False, "--no-sync", help="Whether to run the sync.")
):
    asyncio.get_event_loop().run_until_complete(_bet_stats(daily, n_pages, no_sync))


async def _bet_stats(daily, n_pages, no_sync):
    """Get stats on bets."""
    if not no_sync and not daily:
        # if conf.Bovada.IS_ACTIVE:
        #     txn_history.validate(n_pages=1, verbose=False)
        if conf.BetWhale.IS_ACTIVE:
            for i in conf.BETWHALE_CONFIGS.keys():
                asyncio.get_event_loop().run_until_complete(bw_ws.run_txns(account_id=i))
        for site, sync_fcn in maps.SITE_SYNC_FCN.items():
            # try:
            await sync_fcn(n_pages=n_pages)
            # except Exception as e:
            #     print(f"Failed to sync {site}: {e}")

    if daily:
        if n_pages == 1:
            n_pages = 10
        return await stats.print_daily_bet_stats_by_book(n_pages)
    return await stats.print_bet_stats()


@app.command("clean", rich_help_panel="Utils and Configs")
def clean(sport_id: int = typer.Option(1, "--sport-id", "-s", help="Sport ID to look for similar names.")):
    """Find similar team names to add to mappings."""
    find_similar_teams(sport_id=sport_id)


@app.command("add_team_map", rich_help_panel="Utils and Configs")
def add_team_map(
    team_name: str,
    special_name: str,
):
    """Add a team name mapping."""
    add_special_team_mapping(team_name, special_name)


@app.command("add_league_map", rich_help_panel="Utils and Configs")
def add_league_map(
    team_name: str,
    special_name: str,
):
    """Add a league name mapping."""
    add_league_mapping(team_name, special_name)


@app.command("bet", rich_help_panel="Main Commands")
def bet_fcn(
    line_ids: str = typer.Option(..., "--line-ids", "-l", help="Comma separated line ids."),
    alert_ids: str = typer.Option(..., "--alert-ids", "-a", help="Comma separated alert ids."),
):
    """Place bet on existing line."""
    lineids = [int(x) for x in line_ids.split(",")]
    alertids = [int(x) for x in alert_ids.split(",")]
    assert len(lineids) == len(alertids), f"Lengths must be the same... Got {line_ids}, {alert_ids}"
    with db.get_session() as session:
        for line_id, alert_id in zip(lineids, alertids):
            line = session.query(db.Line).filter(db.Line.id == line_id).first()
            alert = session.query(db.PodAlert).filter(db.PodAlert.id == alert_id).first()
            # print(f"Async placing bet: {line}")
            if not line or not alert:
                print(f"Line or alert not found: {line_id}={line}, {alert_id}={alert}")
                continue
            amount = bet_amount.get_bet_amount(line, alert)
            if amount <= 0:
                pod_logger.info(f"      $0 bet amount for {line.book.name}. Skipping.")
                continue
            if len(lineids) > 3:
                if alert.bet_limit <= 10000:
                    new_amount = round(amount / (len(lineids) - 2) * 1.5, 2)
                    pod_logger.info(
                        f"      Multiple lines. Reducing bet amount from ${amount} -> ${new_amount}"
                    )
                    amount = new_amount

            bet_fcn = maps.BET_FCN_BY_BOOK_ID[line.book_id]
            asyncio.get_event_loop().run_until_complete(bet_fcn(session, line, alert, amount=amount))


@app.command("inspect", rich_help_panel="Metrics and Stats")
def inspect_bets(
    book_id: int = typer.Option(None, "--book-id", "-b", help="Book IDt= to look at."),
):
    """Inspect recent bets."""
    with db.get_session() as session:
        bet_query = session.query(
            db.Bet
        ).filter(
            db.Bet.alert_id > 0
        )
        if book_id:
            bet_query = bet_query.filter(db.Bet.book_id == book_id)
        bets = bet_query.order_by(
            db.Bet.created_at.desc()
        ).limit(20).all()
        for bet in bets[::-1]:
            color = "green" if bet.status == "SUCCESS" else "red"
            print(
                f"[{color}][{bet.created_at}] {bet.__repr__()} - {bet.fail_reason[:50] if bet.fail_reason else ''}[/{color}]"
            )
        print(f"[{dt.datetime.utcnow()}] <-- Current Time")


@db_cmd.command("init")
def db_init():
    """Initialize the database."""
    db.init_db()


@db_cmd.command("update")
def db_update():
    """Initialize the database."""
    db.update_db()


@config_cmd.command("show")
def show_config(prefix: str = typer.Option(..., "--prefix", "-p", help="Config key prefix to display")):
    """Show the current configuration."""
    config = Config("config.toml").get_config()
    def display_config(config, prefix=""):
        for key, value in config.items():
            if isinstance(value, dict):
                display_config(value, f"{prefix}{key}.")
            else:
                print(f"[green bold]{prefix}{key}[/green bold]: {value}")
                
    display_config(config)


@app.command("bw", rich_help_panel="Utils and Configs")
def bw_auth(
    auth_token: str,
    account_id: int,# = typer.Option(..., "--accountid", "-a", help="Account ID."),
):
    """Update BetWhale auth token easily"""
    bw.update_auth_token(auth_token, account_id=account_id)


@app.command("eg", rich_help_panel="Utils and Configs")
def eg_auth(auth_token: str):
    """Update EveryGame auth token easily"""
    eg.update_auth_token(auth_token)


@app.command("bv", rich_help_panel="Utils and Configs")
def bv_auth(auth_token: str):
    """Update Bovada auth token easily"""
    bv.update_auth(auth_token)


@app.command("eval", rich_help_panel="ML")
def ml_eval(n_days: int = typer.Option(7, "--n-days", "-n", help="Days to eval model.")):
    """Run ML eval on last n days."""
    from src.ml.eval import evaluate_model
    evaluate_model(n_days)


@app.command("browse", rich_help_panel="Utils and Configs")
def browse(site_proxy: str = typer.Option(None, "--site-proxy", "-s", help="Site to browse with proxy.")):
    """Open the browser with the proxy."""
    from src.utils.config import Config
    proxy = SmartProxy.from_config(conf.books[site_proxy].get("proxy", {}) if site_proxy else {})
    browsers.get_browser(headless=False, proxy=proxy.get_dict(True))
