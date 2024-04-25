"""Cli entry point for everything."""
import caffeine
import click

from src import db, async_fcns
from src.book.bovada import txn_history
from src.book.betonline import core as bo
from src.book.betwhale import core as bw
from src.book.sbetting import core as sb
from src.db.cleanup import find_similar_teams
from src.match_bet import arb
from src.report import stats
from src.pod import fetch as pod
from src.pod import maps


@click.group("main")
def main():
    """Cli entry-point"""


@main.command("auth")
@click.option("-s", "--site", default=None, help="The site to sync.")
def auth(site: str):
    """Authenticate the site."""
    if site:
        auth_fcn = maps.SITE_AUTH_FCN[site.strip().lower()]
        auth_fcn(force=True)
        return
    for site, auth_fcn in maps.SITE_AUTH_FCN.items():
        auth_fcn()


@main.command("run")
@click.option(
    "-b",
    "--no-bet",
    default=False,
    is_flag=True,
    help="Whether to place bets.",
)
def run(no_bet: bool = False):
    """Run the main loop."""
    try:
        caffeine.on(display=False)
        pod.run(place_bets=not no_bet)
    except KeyboardInterrupt:
        caffeine.off()


@main.command("sync")
@click.option("-s", "--site", default=None, help="The site to scrape.")
@click.option("-n", "--number", default=3, help="Number of pages to search through.")
def sync(site: str, number: int):
    """Sync txns."""
    if site:
        sync_fcn = maps.SITE_SYNC_FCN[site.strip().lower()]
        return sync_fcn(n_pages=number)
    for site, sync_fcn in maps.SITE_SYNC_FCN.items():
        sync_fcn(n_pages=number)


@main.command("bal")
def balance():
    """Get the balance."""
    for site, balance_fcn in maps.BALANCE_FCN_BY_BOOK.items():
        _ = balance_fcn(log=True)


@main.command("scrape")
@click.option("-s", "--site", default=None, help="The site to scrape.")
@click.option("-a", "--all-sports", default=False, is_flag=True, help="Scrape all sports?.")
@click.option("--async", "async_", default=False, is_flag=True, help="Run async.")
def scrape(site: str, all_sports: bool = False, async_: bool = False):
    """Scrape the site."""
    if site:
        scrape_fcn = maps.SITE_SCRAPE_FCN[site.strip().lower()]
        scrape_fcn(all_sports=all_sports)
        return
    for site, fcn in maps.SITE_SCRAPE_FCN.items():
        if async_:
            async_fcns.scrape(site, all_sports)
        else:
            fcn(all_sports=all_sports)


@main.command("arb")
@click.option(
    "--all-events",
    "-a",
    default=True,
    is_flag=True,
    help="Run on all events."
)
@click.option(
    "--forever",
    "-f",
    default=False,
    is_flag=True,
    help="Run forever."
)
@click.option(
    "--limit-alerts",
    "-l",
    default=1000,
    type=int,
    help="# of previous alerts to search events for."
)
@click.option(
    "--match-string",
    "-m",
    default=None,
    type=str,
    help="Run forever."
)
@click.option(
    "--max-bet",
    "-b",
    default=False,
    is_flag=True,
    help="Bet the max amount possible."
)
@click.option(
    "--verbose",
    "-v",
    default=False,
    is_flag=True,
    help="Print everything."
)
def run_arb(
    all_events: bool = True,
    forever: bool = False,
    limit_alerts: int = 1000,
    match_string: str = None,
    max_bet: bool = False,
    verbose: bool = False,
):
    """Search events for arb opportunities."""
    while True:
        if all_events:
            arb.run_once(match_string=match_string, max_bet=max_bet, verbose=verbose)
        else:
            arb.monitor_alerts(limit_alerts=limit_alerts)
        if not forever:
            break


@main.command("stats")
@click.option(
    "--daily",
    "-d",
    default=False,
    is_flag=True,
    help="Whether to run daily stats."
)
@click.option(
    "--n-pages",
    "-n",
    default=1,
    help="The number of pages to scrape.",
)
@click.option(
    "--no-sync",
    default=False,
    is_flag=True,
    help="Whether to run the sync.",
)
def bet_stats(
    daily: bool = False,
    n_pages: int = 1,
    no_sync: bool = False,
):
    """Get stats on bets."""
    if not no_sync and not daily:
        bo.refresh_auth_token()
        sb.refresh_auth_token()
        txn_history.validate(n_pages=1, verbose=False)
        for site, sync_fcn in maps.SITE_SYNC_FCN.items():
            sync_fcn(n_pages=n_pages)
    if daily:
        return stats.print_daily_bet_stats()
    return stats.print_bet_stats()


@main.command("clean")
@click.option(
    "--sport-id",
    "-s",
    default=1,
    help="Sport ID to look for similar names."
)
def clean(sport_id: int):
    find_similar_teams(sport_id=sport_id)


@main.command("bw")
@click.argument("auth_token", type=str)
def bw_auth(auth_token: str):
    """Update BetWhale auth token easily"""
    bw.update_auth_token(auth_token)


@main.group("db")
def db_group():
    """DB group"""


@db_group.command("init")
def db_init():
    """Init the db."""
    db.init_db()


if __name__ == "__main__":
    main()
