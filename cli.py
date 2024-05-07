"""Cli entry point for everything."""
import datetime as dt

import caffeine
import click

from src import db, async_fcns, bet_amount
from src.bet.utils import green, red
from src.book.bovada import txn_history
from src.book.betonline import core as bo
from src.book.betwhale import core as bw
from src.book.everygame import core as eg
from src.book.sbetting import core as sb
from src.db.cleanup import find_similar_teams
from src.match_bet import arb
from src.report import stats
from src.pod import fetch as pod
from src.pod import logger as pod_logger
from src.pod import maps

# TODO: 
# - Add a `--help` option to each command.
# - Use `click.argument` instead of `click.option` where appropriate.
# - Consider using `typer` instead of click. Typer uses click but is easier to use and compile to an actual CLI binary.
# - Break these out into separate files within a new folder, similarly mapped to the `src` directory. 
# - Change `src` direrctory name to `tools` and `cli` or `commands` or something like that.
# - Use FastAPI to create an API for these commands. This will allow you to use the same codebase for both CLI and API since
#   we won't have to write the logic twice. This will also allow you to create a web interface for these commands if you want,
#   which I'm much better at making now.

# TODO: Here's an example of how you could structure the directories for the cli, tooling, API & database models:
# cli/
# ├── __init__.py
# ├── commands
# │   ├── __init__.py
# │   ├── auth.py
# │   ├── bet.py
# │   ├── clean.py
# │   ├── db.py
# │   ├── main.py
# │   ├── run.py
# │   ├── scrape.py
# │   └── stats.py


# api/
# ├── __init__.py
# ├── main.py
# ├── routes
# │   ├── __init__.py
# │   ├── auth.py
# │   ├── bet.py
# │   ├── clean.py
# │   ├── db.py
# │   ├── main.py
# │   ├── run.py
# │   ├── scrape.py
# │   └── stats.py


# tools/
# ├── __init__.py
# ├── bet_amount.py
# ├── bet.py
# ├── cli.py
# ├── commands
# │   ├── __init__.py
# │   ├── auth.py
# │   ├── bet.py
# │   ├── clean.py
# │   ├── db.py
# │   ├── main.py
# │   ├── run.py
# │   ├── scrape.py
# │   └── stats.py

# models/
# ├── __init__.py
# ├── bet.py
# ├── line.py
# ├── pod.py
# ├── sport.py
# ├── team.py
# ├── user.py
# ├── utils.py
# ├── wallet.py

# This way, you can keep the CLI commands separate from the database models and other utility functions.
# This will make it easier to maintain and test the codebase as it grows. It will also make it easier to add new features
# and refactor existing code. It doesn't have to be exactly like this, but this is a good starting point for organizing the codebase.

# I'll help implement this structure if you're good with it. Let me know if you have any questions or concerns.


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


@main.command("rub")
@click.option(
    "-b",
    "--no-bet",
    default=False,
    is_flag=True,
    help="Whether to place bets.",
)
def rub(no_bet: bool = False):
    """Run the main loop."""
    print("Wow, you can't spell 'run'?")
    run(no_bet=no_bet)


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
            # async_fcns.sync(site.lower(), n_pages=n_pages)
            try:
                sync_fcn(n_pages=n_pages)
            except Exception as e:
                print(f"Failed to sync {site}: {e}")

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


@main.command("bet")
@click.option("--line-ids", "-l", type=str, help="Comma separated line ids.")
@click.option("--alert-ids", "-a", type=str, help="Comma separated alert ids.")
def bet_fcn(line_ids: str, alert_ids: str):
    """Place bet on existing line."""
    lineids = [int(x) for x in line_ids.split(",")]
    alertids = [int(x) for x in alert_ids.split(",")]
    # Validate lengths are the same
    assert len(lineids) == len(alertids), f"Lengths must be the same... Got {line_ids}, {alert_ids}"
    with db.get_session() as session:
        for line_id, alert_id in zip(lineids, alertids):
            line = session.query(db.Line).filter(db.Line.id == line_id).first()
            alert = session.query(db.PodAlert).filter(db.PodAlert.id == alert_id).first()
            if not line or not alert:
                print(f"Line or alert not found: {line_id}={line}, {alert_id}={alert}")
                continue
            amount = bet_amount.get_bet_amount(line, alert)
            if amount <= 0:
                pod_logger.info(f"      $0 bet amount for {line.book.name}. Skipping.")
                continue
            if len(lineids) > 3:
                if alert.bet_limit <= 10000:
                    # Reduce bet amount for multiple lines
                    new_amount = round(amount / (len(lineids) - 2) * 1.5, 2)
                    pod_logger.info(
                        f"      Multiple lines. Reducing bet amount from ${amount} -> ${new_amount}"
                    )
                    amount = new_amount

            bet_fcn = maps.BET_FCN_BY_BOOK_ID[line.book_id]
            bet_fcn(session, line, alert, amount=amount)



@main.command("bets")
def inspect_bets():
    """Inspect recent bets."""
    with db.get_session() as session:
        # Get last 10 bets and print
        bets = session.query(
            db.Bet
        ).filter(
            db.Bet.alert_id > 0
        ).order_by(
            db.Bet.created_at.desc()
        ).limit(10).all()
        for bet in bets[::-1]:
            color = green if bet.status == "SUCCESS" else red
            print(color(
                f"[{bet.created_at}] {bet.__repr__()} - {bet.fail_reason[:50] if bet.fail_reason else ''}"
            ))
        print(f"[{dt.datetime.utcnow()}] <-- Current Time")


@main.command("bw")
@click.argument("auth_token", type=str)
def bw_auth(auth_token: str):
    """Update BetWhale auth token easily"""
    bw.update_auth_token(auth_token)


@main.command("eg")
@click.argument("auth_token", type=str)
def eg_auth(auth_token: str):
    """Update EveryGame auth token easily"""
    eg.update_auth_token(auth_token)


@main.group("db")
def db_group():
    """DB group"""


@db_group.command("init")
def db_init():
    """Init the db."""
    db.init_db()


if __name__ == "__main__":
    main()
