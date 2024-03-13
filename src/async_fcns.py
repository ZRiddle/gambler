
import sys
from subprocess import Popen


def scrape(sitename: str, all_sports: bool = False):
    """Scrape the lines in a subprocess."""
    if all_sports:
        return Popen([sys.executable, "cli.py", "scrape", "-s", sitename.lower(), "-a"])
    return Popen([sys.executable, "cli.py", "scrape", "-s", sitename.lower()])




