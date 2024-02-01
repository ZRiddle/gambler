import os

from src import leagues

_HOME = os.path.expanduser("~")
_DOWNLOADS = os.path.join(_HOME, "Downloads/")
_ALL_COOKIES_FILEPATH = os.path.join(_DOWNLOADS, "all_cookies.txt")
_SPORTS_WITHOUT_TEAM_NAMES = [
    leagues.Sport.TENNIS,
    leagues.Sport.TABLE_TENNIS,
    leagues.Sport.MMA,
    leagues.Sport.BOXING,
]


def read_site_cookies(site: str) -> dict:
    """Read cookies from Downloads are return dict."""
    with open(f"{_DOWNLOADS}{site}.cookies.txt") as f:
        rows = f.readlines()
    output = {}
    for row in rows:
        if row.startswith("#") or row == "\n":
            continue
        vals = row.strip().split("\t")
        output[vals[-2]] = vals[-1]

    return output


def read_all_cookies(site: str) -> dict:
    """Read all cookies from a domain are return dict."""
    with open(_ALL_COOKIES_FILEPATH) as f:
        rows = f.readlines()
    output = {}
    for row in rows:
        if row.startswith("#") or row == "\n":
            continue
        vals = row.strip().split("\t")
        if site.lower() in vals[0].lower():
            output[vals[-2]] = vals[-1]

    return output


def clean_esports_name(name: str) -> str:
    name = name.lower()
    name = name.replace(" esports", "")
    name = name.replace(" e-sports", "")
    name = name.replace(" gaming", "")
    name = name.replace("AF willhaben", "Austrian Force")

    return name


def _get_last_name_only(name: str) -> str:
    """Get last name only for sports like tennis and MMA."""
    if "," in name:
        # Assume it's Last, First
        names = [x.strip() for x in name.split(",")]
        return names[0]
    if " " not in name.strip():
        return name
    names = [x.strip() for x in name.strip().split(" ")]
    if len(names[-1]) > 1:
        return names[-1]
    return names[-2]


def _clean_doubles_name(name: str) -> str:
    """Clean doubles name to last names only

    input:  "Gonzalez M / Molteni A"
    output: "Gonzalez & Molteni"
    """
    if "/" in name:
        p1, p2 = name.strip().split("/")
        p1 = _get_last_name_only(p1)
        p2 = _get_last_name_only(p2)
        return f"{p1} & {p2}"
    if "&" in name:
        return name
    return _get_last_name_only(name)


def clean_name(name: str, sport: leagues.Sport) -> str:
    if sport in _SPORTS_WITHOUT_TEAM_NAMES:
        return _clean_doubles_name(name)

    return name
