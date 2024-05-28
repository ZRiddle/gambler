
import sys
from subprocess import Popen
from typing import Optional, List

from src.book.betonline import core as bo
from src.book.sbetting import core as sb

_POPEN_ARGS = {
    "universal_newlines": True,
    "shell": True,
}


def scrape(sitename: str, all_sports: bool = False):
    """Scrape the lines in a subprocess."""
    if all_sports:
        return Popen([sys.executable, "gm/main.py", "scrape", "-s", sitename.lower(), "-a"], **_POPEN_ARGS)
    return Popen([sys.executable, "gm/main.py", "scrape", "-s", sitename.lower()], **_POPEN_ARGS)


def auth(sitename: Optional[str] = None):
    """Scrape the lines in a subprocess."""
    if sitename.lower() == "betonline":
        bo.clear_auth_data()
    elif sitename.lower() == "sbetting":
        sb.clear_auth_data()
    if sitename:
        return Popen([sys.executable, "gm/main.py", "auth", "-s", sitename.lower()], **_POPEN_ARGS)
    return Popen([sys.executable, "gm/main.py", "auth"], **_POPEN_ARGS)


def sync(sitename: str, n_pages: int = 3):
    """Sync the bets in a subprocess."""
    return Popen([sys.executable, "gm/main.py", "sync", "-s", sitename.lower(), "-n", str(n_pages)], **_POPEN_ARGS)


def place_bets(line_ids: List[int], alert_ids: List[int]):
    """Place bets async."""
    return Popen([
        sys.executable, "gm/main.py", "bet",
        "-l", ",".join(map(str, line_ids)),
        "-a", ",".join(map(str, alert_ids))
    ], **_POPEN_ARGS)
