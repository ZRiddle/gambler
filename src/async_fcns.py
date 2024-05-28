
from subprocess import Popen

from typing import Optional, List

from src.book.betonline import core as bo
from src.book.sbetting import core as sb


def scrape(sitename: str, all_sports: bool = False):
    """Scrape the lines in a subprocess."""
    if all_sports:
        return Popen(["poetry", "run", "gm", "scrape", "-s", sitename.lower(), "-a"])
    return Popen(
        ["poetry", "run", "gm", "scrape", "-s", sitename.lower()],
    )


def auth(sitename: Optional[str] = None):
    """Scrape the lines in a subprocess."""
    if sitename.lower() == "betonline":
        bo.clear_auth_data()
    elif sitename.lower() == "sbetting":
        sb.clear_auth_data()
    if sitename:
        return Popen(["poetry", "run", "gm", "auth", "-s", sitename.lower()])
    return Popen(["poetry", "run", "gm", "auth"])


def sync(sitename: str, n_pages: int = 3):
    """Sync the bets in a subprocess."""
    return Popen(["poetry", "run", "gm", "sync", "-s", sitename.lower(), "-n", str(n_pages)])


def place_bets(line_ids: List[int], alert_ids: List[int]):
    """Place bets async."""
    return Popen([
        "poetry", "run", "gm", "bet",
        "-l", ",".join(map(str, line_ids)),
        "-a", ",".join(map(str, alert_ids))
    ])
