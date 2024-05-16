"""Cli entry point for everything."""
import datetime as dt

import caffeine
import typer

from tools import db, async_fcns, bet_amount, global_config as conf
from tools.bet.utils import green, red
from tools.book.bovada import txn_history
from tools.book.betonline import core as bo
from tools.book.betwhale import core as bw
from tools.book.everygame import core as eg
from tools.book.sbetting import core as sb
from tools.db.cleanup import find_similar_teams
from tools.match_bet import arb
from tools.report import stats
from tools.pod import fetch as pod
from tools.pod import logger as pod_logger
from tools.pod import maps

app = typer.Typer()
config_cmd = typer.Typer()
db_cmd = typer.Typer()

app.add_typer(config_cmd, name="config")
app.add_typer(db_cmd, name="db")


@app.command("auth")
def auth(site: str = typer.Option(None, help="The site to sync.")):
    """Authenticate the site."""
    if site:
        auth_fcn = maps.SITE_AUTH_FCN[site.strip().lower()]
        auth_fcn(force=True)
    else:
        for site, auth_fcn in maps.SITE_AUTH_FCN.items():
            auth_fcn()

@app.command("run")
def run(no_bet: bool = typer.Option(False, "--no-bet", "-b", help="Whether to place bets.")):
    """Run the main loop."""
    try:
        caffeine.on(display=False)
        pod.run(place_bets=not no_bet)
    except KeyboardInterrupt:
        caffeine.off()

@app.command("sync")
def sync(
    site: str = typer.Option(None, "--site", "-s", help="The site to scrape."),
    number: int = typer.Option(3, "--number", "-n", help="Number of pages to search through.")
):
    """Sync txns."""
    if site:
        sync_fcn = maps.SITE_SYNC_FCN[site.strip().lower()]
        sync_fcn(n_pages=number)
    else:
        for site, sync_fcn in maps.SITE_SYNC_FCN.items():
            sync_fcn(n_pages=number)

@app.command("bal")
def balance():
    """Get the balance."""
    for site, balance_fcn in maps.BALANCE_FCN_BY_BOOK.items():
        _ = balance_fcn(log=True)

@app.command("scrape")
def scrape(
    site: str = typer.Option(None, "--site", "-s", help="The site to scrape."),
    all_sports: bool = typer.Option(False, "--all-sports", "-a", help="Scrape all sports?."),
    async_: bool = typer.Option(False, "--async", help="Run async.")
):
    """Scrape the site."""
    if site:
        scrape_fcn = maps.SITE_SCRAPE_FCN[site.strip().lower()]
        scrape_fcn(all_sports=all_sports)
    else:
        for site, fcn in maps.SITE_SCRAPE_FCN.items():
            if async_:
                async_fcns.scrape(site, all_sports)
            else:
                fcn(all_sports=all_sports)

@app.command("arb")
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

@app.command("stats")
def bet_stats(
    daily: bool = typer.Option(False, "--daily", "-d", help="Whether to run daily stats."),
    n_pages: int = typer.Option(1, "--n-pages", "-n", help="The number of pages to scrape."),
    no_sync: bool = typer.Option(False, "--no-sync", help="Whether to run the sync.")
):
    """Get stats on bets."""
    if not no_sync and not daily:
        if conf.BetOnline.IS_ACTIVE:
            bo.refresh_auth_token()
        if conf.SBetting.IS_ACTIVE:
            sb.refresh_auth_token()
        if conf.Bovada.IS_ACTIVE:
            txn_history.validate(n_pages=1, verbose=False)
        for site, sync_fcn in maps.SITE_SYNC_FCN.items():
            try:
                sync_fcn(n_pages=n_pages)
            except Exception as e:
                print(f"Failed to sync {site}: {e}")

    if daily:
        return stats.print_daily_bet_stats(n_pages)
    return stats.print_bet_stats()

@app.command("clean")
def clean(sport_id: int = typer.Option(1, "--sport-id", "-s", help="Sport ID to look for similar names.")):
    find_similar_teams(sport_id=sport_id)

@app.command("bet")
def bet_fcn(
    line_ids: str = typer.Option(..., "--line-ids", "-l", help="Comma separated line ids."),
    alert_ids: str = typer.Option(..., "--alert-ids", "-a", help="Comma separated alert ids.")
):
    """Place bet on existing line."""
    lineids = [int(x) for x in line_ids.split(",")]
    alertids = [int(x) for x in alert_ids.split(",")]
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
                    new_amount = round(amount / (len(lineids) - 2) * 1.5, 2)
                    pod_logger.info(
                        f"      Multiple lines. Reducing bet amount from ${amount} -> ${new_amount}"
                    )
                    amount = new_amount

            bet_fcn = maps.BET_FCN_BY_BOOK_ID[line.book_id]
            bet_fcn(session, line, alert, amount=amount)

@app.command("bets")
def inspect_bets():
    """Inspect recent bets."""
    with db.get_session() as session:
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

@app.command("bw")
def bw_auth(auth_token: str = typer.Argument(..., help="Auth token for BetWhale")):
    """Update BetWhale auth token easily"""
    bw.update_auth_token(auth_token)

@app.command("eg")
def eg_auth(auth_token: str = typer.Argument(..., help="Auth token for EveryGame")):
    """Update EveryGame auth token easily"""
    eg.update_auth_token(auth_token)


@db_cmd.command("init")
def db_init():
    """Init the db."""
    db.init_db()


@config_cmd.command("create")
def create_config(key: str, value: str):
    """Create a new configuration setting."""
    if CONFIG_FILE.exists():
        config = tomllib.load(CONFIG_FILE)
    else:
        config = {}

    keys = key.split('.')
    d = config
    for k in keys[:-1]:
        if k not in d:
            d[k] = {}
        d = d[k]
    d[keys[-1]] = value

    with CONFIG_FILE.open("w") as f:
        toml.dump(config, f)
    typer.echo(f"Created config setting {key}={value}")

@config_cmd.command("read")
def read_config(key: str):
    """Read a configuration setting."""
    if CONFIG_FILE.exists():
        config = toml.load(CONFIG_FILE)
    else:
        typer.echo("Config file not found.")
        raise typer.Exit()

    keys = key.split('.')
    d = config
    try:
        for k in keys:
            d = d[k]
        typer.echo(f"{key}={d}")
    except KeyError:
        typer.echo(f"Key {key} not found in config.")
        raise typer.Exit()

@config_cmd.command("update")
def update_config(key: str, value: str):
    """Update a configuration setting."""
    if CONFIG_FILE.exists():
        config = toml.load(CONFIG_FILE)
    else:
        typer.echo("Config file not found.")
        raise typer.Exit()

    keys = key.split('.')
    d = config
    for k in keys[:-1]:
        if k not in d:
            d[k] = {}
        d = d[k]
    d[keys[-1]] = value

    with CONFIG_FILE.open("w") as f:
        toml.dump(config, f)
    typer.echo(f"Updated config setting {key}={value}")

@config_cmd.command("delete")
def delete_config(key: str):
    """Delete a configuration setting."""
    if CONFIG_FILE.exists():
        config = toml.load(CONFIG_FILE)
    else:
        typer.echo("Config file not found.")
        raise typer.Exit()

    keys = key.split('.')
    d = config
    try:
        for k in keys[:-1]:
            d = d[k]
        del d[keys[-1]]

        with CONFIG_FILE.open("w") as f:
            toml.dump(config, f)
        typer.echo(f"Deleted config setting {key}")
    except KeyError:
        typer.echo(f"Key {key} not found in config.")
        raise typer.Exit()
