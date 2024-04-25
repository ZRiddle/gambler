
import sys
from subprocess import Popen
from typing import Optional

from src.book.betonline import core as bo
from src.book.sbetting import core as sb


def scrape(sitename: str, all_sports: bool = False):
    """Scrape the lines in a subprocess."""
    if all_sports:
        return Popen([sys.executable, "cli.py", "scrape", "-s", sitename.lower(), "-a"])
    return Popen([sys.executable, "cli.py", "scrape", "-s", sitename.lower()])


def auth(sitename: Optional[str] = None):
    """Scrape the lines in a subprocess."""
    if sitename.lower() == "betonline":
        bo.clear_auth_data()
    elif sitename.lower() == "sbetting":
        sb.clear_auth_data()
    if sitename:
        return Popen([sys.executable, "cli.py", "auth", "-s", sitename.lower()])
    return Popen([sys.executable, "cli.py", "auth"])


def sync(sitename: str):
    """Sync the bets in a subprocess."""
    return Popen([sys.executable, "cli.py", "sync", "-s", sitename.lower()])
