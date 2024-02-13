"""Cli entry point for everything."""
from typing import Dict

import caffeine
import click

from src import db
from src.bovada import scrape as bovada_scrape
from src.pod import fetch as pod


_SITE_SYNC_FCN_MAPPING: Dict[str, callable] = {
    "Bovada": bovada_scrape.update_bets_from_txns,
}


@click.group("main")
def main():
    """Cli entry-point"""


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
@click.option("-s", "--site", default="Bovada", help="The site to sync.")
def sync(site: str = "Bovada"):
    """Sync the site."""
    sync_fcn = _SITE_SYNC_FCN_MAPPING[site]
    sync_fcn()


@main.command("bet_stats")
@click.option(
    "--no-sync",
    default=False,
    is_flag=True,
    help="Whether to run the sync.",
)
def bet_stats(no_sync: bool = False):
    if not no_sync:
        for site, fcn in _SITE_SYNC_FCN_MAPPING.items():
            fcn()
    """Get stats on bets."""
    pod.print_bet_stats()


@main.group("db")
def db_group():
    """DB group"""


@db_group.command("init")
def db_init():
    """Init the db."""
    db.init_db()


if __name__ == "__main__":
    main()
