
import sys
from subprocess import Popen


def scrape(sitename: str):
    """Scrape the lines in a subprocess."""
    return Popen([sys.executable, "cli.py", "scrape", "-s", sitename.lower()])



