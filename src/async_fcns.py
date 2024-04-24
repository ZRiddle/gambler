
import sys
from subprocess import Popen
from typing import Optional


def scrape(sitename: str, all_sports: bool = False):
    """Scrape the lines in a subprocess."""
    if all_sports:
        return Popen([sys.executable, "cli.py", "scrape", "-s", sitename.lower(), "-a"])
    return Popen([sys.executable, "cli.py", "scrape", "-s", sitename.lower()])


def auth(sitename: Optional[str] = None):
    """Scrape the lines in a subprocess."""
    if sitename:
        return Popen([sys.executable, "cli.py", "auth", "-s", sitename.lower()])
    return Popen([sys.executable, "cli.py", "auth"])




