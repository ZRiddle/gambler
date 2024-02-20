import json
import os
import re

from src.bet import logger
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

_MONEYLINE_MATCHES = [
    "fight winner",
    "moneyline",
    "money line",
    "match winner",
    "to win the bout",
    "3-way moneyline",
]

_POINT_SPREAD_MATCHES = [
    "game spread",
    "spread",
    "point spread",
    "puck line",
    "puck line game",
    "point spread game",
    "game hcp game",
    "handicap game",
    "goal spread",
    "point spread - points",
    "handicap alternate line 1",
    "handicap alternate line 2",
    "handicap alternate line 3",
    "handicap alternate line 4",
]

_TOTAL_MATCHES = [
    "game total",
    "total",
    "over/under",
    "over",
    "under",
    "total points",
    "total - points",
    "total rounds - total rounds under",
    "total rounds - total rounds over",
    "total alternate line 1",
    "total alternate line 2",
    "total alternate line 3",
    "total alternate line 4",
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
        return names[0].title()
    if " " not in name.strip():
        return name.title()
    names = [x.strip() for x in name.strip().split(" ")]
    if len(names[-1]) > 1 and names[-1].lower() not in ["jr", "sr", "ii", "iii", "iv"]:
        return names[-1].title()
    return names[-2].title()


def _clean_doubles_name(name: str) -> str:
    """Clean doubles name to last names only.

    input:  "Gonzalez M / Molteni A"
    output: "Gonzalez & Molteni"
    """
    if "/" in name:
        p1, p2 = name.strip().split("/")
        p1 = _get_last_name_only(p1).strip()
        p2 = _get_last_name_only(p2).strip()
        return f"{p1} & {p2}"
    if "&" in name:
        return name.title()
    return _get_last_name_only(name)


def clean_name(name: str, sport: leagues.Sport) -> str:
    """Clean name for DB."""

    name = (
        name.lower()
        .replace(".", "")
        .replace("å", "a")
        .replace("â", "a")
        .replace("ä", "a")
        .replace("à", "a")
        .replace("á", "a")
        .replace("ã", "a")
        .replace("ā", "a")
        .replace("ă", "a")
        .replace("ą", "a")
        .replace("ç", "c")
        .replace("ć", "c")
        .replace("č", "c")
        .replace("ĉ", "c")
        .replace("ċ", "c")
        .replace("ď", "d")
        .replace("æ", "ae")
        .replace("ǽ", "ae")
        .replace("đ", "d")
        .replace("é", "e")
        .replace("ë", "e")
        .replace("ē", "e")
        .replace("ė", "e")
        .replace("ę", "e")
        .replace("è", "e")
        .replace("ê", "e")
        .replace("ğ", "g")
        .replace("ð", "d")
        .replace("ƒ", "f")
        .replace("ħ", "h")
        .replace("ı", "i")
        .replace("ì", "i")
        .replace("í", "i")
        .replace("î", "i")
        .replace("ï", "i")
        .replace("į", "i")
        .replace("ĵ", "j")
        .replace("ķ", "k")
        .replace("ĺ", "l")
        .replace("ľ", "l")
        .replace("ł", "l")
        .replace("ñ", "n")
        .replace("ø", "o")
        .replace("ǿ", "o")
        .replace("ó", "o")
        .replace("ò", "o")
        .replace("ô", "o")
        .replace("õ", "o")
        .replace("ö", "o")
        .replace("œ", "oe")
        .replace("ß", "ss")
        .replace("þ", "th")
        .replace("ŧ", "t")
        .replace("ù", "u")
        .replace("ú", "u")
        .replace("û", "u")
        .replace("ū", "u")
        .replace("ů", "u")
        .replace("ŭ", "u")
        .replace("ũ", "u")
        .replace("ų", "u")
        .replace("ŵ", "w")
        .replace("ý", "y")
        .replace("ÿ", "y")
        .replace("ü", "ue")
        .replace("fc ", "")
        .replace("sc ", "")
        .replace("bc ", "")
        .replace(" iii", "")
        .replace("(games)", "")
        .replace("(points)", "")
        .replace(" - 1h", "")  # Half
        .replace(" - 1q", "")  # Quarters
        .replace(" - 2q", "")
        .replace(" - 3q", "")
        .replace(" - 4q", "")
        .replace(" - 1p", "")  # Periods
        .replace(" - 2p", "")
        .replace(" - 3p", "")
        .replace(" - 1s", "")  # Sets
        .replace(" - 2s", "")
        .replace(" - 3s", "")
        .replace(" - 1inn", "")  # Innings
        .replace("farjestads", "farjestad")
        .replace("homenetmen", "homentmen")
        .replace("val dor", "valdor")
        .replace("-", " ")
    )

    if len(name) > 2 and name[-2] == " ":
        name = name[:-2]
    if name[:3].lower() in [
        "ac ", "ad ", "as ", "cd ", "cf ", "cs ", "cr ", "cv ",
        "es ", "fc ", "fk ", "hk ", "hc ", "hp ", "if ", "ifk", "ik ",
        "ks ", "kks", "kv ", "js ", "nk ", "gs ",
        "rc ", "rsb", "sd ", "ssv", "sv ", "sk ", "tsg"
        "ud ", "uts", "us ", "uc ", "uf ", "vfb"
    ]:
        name = name[3:].strip()

    for i in range(2):
        if name[-3:].lower() in [
            "afc", " ac", "af", " ap", " bc", " bk", " ce", " cf", " df",
            " ec", " es", " fc", " hc", " hk", " hf",
            " if", " ii", " ik", "iii", " jr", " ke", " kk",
            " nc", " pr", " rn", "(w)", " sc", " sk", " sp",
            " sr", "u19", "u20", "u21", "u22", "u23", " rj",
            "ulf", "l1h", "l1q", "l2q", "l3q",

        ]:
            name = name[:-3].strip()
    if sport in _SPORTS_WITHOUT_TEAM_NAMES:
        return _clean_doubles_name(name)
    name = re.sub(r"[^A-Za-z ]+", "", name).title().strip()
    return name


def clean_event_name(event: str, sport: leagues.Sport) -> str:
    """Clean event name for DB."""
    sep = " vs "
    if " @ " in event:
        sep = " @ "
    home, away = event.split(sep)
    return f"{clean_name(home, sport)} vs {clean_name(away, sport)}"


def clean_period_name(period: str) -> str:
    """Clean period name for DB."""
    period = period.replace("Live", "").replace("live", "").strip()
    if not period or period.lower() in ["game", "match", "regulation time", "bout", "game lines"]:
        return "Game"
    if period.lower() in ["1st half", "1st period", "1st set", "first half"]:
        return "1H"
    if period.lower() in ["2nd half", "2nd period", "2nd set", "second half"]:
        return "2H"
    if period.lower() in ["q1", "1st quarter", "first quarter", "first set", "s1", "first period", "p1", "1st period"]:
        return "Q1"
    if period.lower() in ["q2", "2nd quarter", "second quarter", "second set", "s2", "second period", "p2", "2nd period"]:
        return "Q2"
    if period.lower() in ["q3", "3rd quarter", "third quarter", "third set", "s3", "third period", "p3", "3rd period"]:
        return "Q3"
    print(f"Warning: Couldn't match period: '{period}'")
    return period


def clean_market(market: str) -> str:
    """Clean market name for DB."""
    if market.lower() in _MONEYLINE_MATCHES or "3-way" in market.lower() or "money line" in market.lower():
        return "MoneyLine"
    if market.lower() in _POINT_SPREAD_MATCHES or "spread" in market.lower():
        return "Spread"
    if market.lower() in _TOTAL_MATCHES or "total" in market.lower():
        return "Total"
    logger.warn(f"Warning: Couldn't match market: '{market}'")
    return market


def clean_league_name(league: str) -> str:
    return league.replace(" - ", " ")


def build_js_request(url, headers: dict, payload: dict) -> str:
    jsrequest = "var xhr = new XMLHttpRequest();\n"
    jsrequest += f"xhr.open('POST', '{url}', false);\n"
    for k, v in headers.items():
        jsrequest += f"xhr.setRequestHeader('{k}', '{v}');\n"
    param_str = json.dumps(payload).replace(" ", "")
    jsrequest += f"xhr.send('{param_str}');\n"
    jsrequest += "return xhr.response;"
    return jsrequest

