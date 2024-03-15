import json
import os
import re

from unidecode import unidecode

from src import leagues
from src import const
from src.bet import logger
from src.market_map import MARKET_MAP
from src.special_team_map import SPECIAL_TEAM_MAP

_HOME = os.path.expanduser("~")
_DOWNLOADS = os.path.join(_HOME, "Downloads/")
_ALL_COOKIES_FILEPATH = os.path.join(_DOWNLOADS, "all_cookies.txt")
SPORTS_WITHOUT_TEAM_NAMES = [
    leagues.Sport.BADMINTON,
    leagues.Sport.BOXING,
    leagues.Sport.BOWLING,
    leagues.Sport.DARTS,
    leagues.Sport.MMA,
    leagues.Sport.SNOOKER,
    leagues.Sport.TABLE_TENNIS,
    leagues.Sport.TENNIS,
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
        # If there's a middle name, get rid of it
        return names[0].title().split(" ")[-1]
    if " " not in name.strip():
        return name.title()
    names = [x.strip() for x in name.strip().split(" ")]
    if len(names[-1]) > 1 and names[-1].lower() not in ["jr", "sr", "ii", "iii", "iv"]:
        return names[-1].title()
    if len(names) > 2 and len(names[-2]) == 1:
        return names[-3].title()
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
        p1, p2 = name.strip().split("&")
        p1 = _get_last_name_only(p1).strip()
        p2 = _get_last_name_only(p2).strip()
        return f"{p1} & {p2}"
    return _get_last_name_only(name)


def clean_name(name: str, sport: leagues.Sport) -> str:
    """Clean name for DB and for comparisons across books."""
    name = unidecode(name.replace(".", ""))
    special_name = SPECIAL_TEAM_MAP.get(name)
    if special_name:
        # Special cases where we need to map the name
        return special_name
    if name[-4:] == " Alt":
        name = name[:-4]
    if name[-5:] == " Sets":
        name = name[:-5]
    name = (
        name.lower()
        .replace("(ca)", "")
        .replace("(women)", "")
        .replace("(corners)", "")
        .replace("(bookings)", "")
        .replace("(wom)", "")
        # .replace("to advance - ", "")
        .replace("lfc ", "")
        .replace("fc ", "")
        # .replace("sc ", "")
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
        .replace(" - reg", "")
        .replace("farjestads", "farjestad")
        .replace("homenetmen", "homentmen")
        .replace("val dor", "valdor")
        # Places
        .replace("munchen", "munich")
        .replace("warszawa", "warsaw")
        # Location in name
        .replace(" town", "")
        .replace(" city", "")
        .replace(" county", "")
        # Sport in name
        .replace("basketball", "")
        .replace(" basket", "")
        .replace(" volley", "")
        .replace("volley ", "")
        # common middle things that don't matter
        .replace(" de ", "")
        .replace(" pfk ", "")

        .replace(" utd", " united")
        .replace("-", " ")
    ).strip()

    if sport in SPORTS_WITHOUT_TEAM_NAMES:
        return _clean_doubles_name(name)

    for i in range(2):
        if len(name) > 2 and name[-2] == " ":
            name = name[:-2]
        if len(name) > 3 and name[2] == " ":
            name = name[3:].strip()
        # Remove common prefixes
        if len(name) > 3 and name[:3].lower() in [
            "adt", "bbk", "csd", "csm", "ehc", "fsv",
            "hnk", "ifk", "ihk", "kaa", "kks", "ksp", "ktp",
            "lsb", "mfk", "mke", "mks", "msk", "msv",
            "pfk", "rsw", "rsb", "sbv", "sku", "ssv", "tsg",
            "umf", "uts", "utd", "vfb", "vfl", "zkk",
        ]:
            name = name[3:].strip()
        if len(name) > 3 and name[-3] == " ":
            name = name[:-3].strip()
        # Remove common suffixes
        if len(name) > 3 and name[-3:].lower() in [
            "afc", "asv", "bsg", "cyc", "iii",
            "(r)", "u19", "u20", "u21", "u22", "u23",
            "ulf", "l1h", "l1q", "l2q", "l3q", "(w)", "bbk",
        ]:
            name = name[:-3].strip()
    name = re.sub(r"[^A-Za-z ]+", "", name).title().strip()
    if name == "Tie":
        return "Draw"
    return name.replace("  ", " ")


def clean_event_name(event: str, sport: leagues.Sport) -> str:
    """Clean event name for DB."""
    sep = " vs "
    if " @ " in event:
        sep = " @ "
    home, away = event.split(sep)
    return f"{clean_name(home, sport)} vs {clean_name(away, sport)}"


def clean_period_name(period: str, verbose: bool = True) -> str:
    """Clean period name for DB."""
    period = period.replace("Live", "").replace("live", "").strip()
    if (
        "regulation" in period.lower() or period.lower() in ["80 mins"]
    ):
        return "Reg"
    if (
        not period
        or period.lower() in ["game", "match", "bout", "game lines"]
    ):
        return "Game"
    if (
        period.lower() in ["1st half", "1st set", "first half", "first 5 innings"]
        or "1st half" in period.lower() or "first half" in period.lower()
        or "frame 1" in period.lower()
    ):
        return "1H"
    if (
        period.lower() in ["2nd half", "2nd period", "2nd set", "second half"]
        or "2nd half" in period.lower() or "second half" in period.lower()
    ):
        return "2H"
    if (
        period.lower() in [
            "q1", "1st quarter", "first quarter", "first set", "s1", "first period", "p1", "1st period", "1st inning",
        ]
        or "1st quarter" in period.lower()
        or "first quarter" in period.lower()
        or "1st period" in period.lower()
        or "first period" in period.lower()
        or "1st set" in period.lower()
        or "1st game" in period.lower()
        or "1st innings" in period.lower()
    ):
        return "Q1"
    if (
        period.lower() in [
            "q2", "2nd quarter", "second quarter", "second set", "s2", "second period", "p2", "2nd period", "2nd inning",
        ]
        or "2nd quarter" in period.lower() or "second quarter" in period.lower()
    ):
        return "Q2"
    if (
        period.lower() in ["q3", "3rd quarter", "third quarter", "third set", "s3", "third period", "p3", "3rd period"]
        or "3rd quarter" in period.lower() or "third quarter" in period.lower()
    ):
        return "Q3"
    if (
        period.lower() in ["q4", "4th quarter", "fourth quarter"]
        or "4th quarter" in period.lower() or "fourth quarter" in period.lower()
    ):
        return "Q4"
    if verbose:
        logger.info(f"Warning: Couldn't match period: '{period}'")
    return "Game"


def clean_market(market: str, sport: leagues.Sport, verbose: bool = True) -> str:
    """Clean market name for DB."""
    if (
        "Exact Goals Scored" in market
        or "Correct Score Group" in market
        or ("Race To" in market and "Corners" in market)
        or "Top Batsman -" in market
        or "Top Bowler -" in market
        or "Round Group Betting" in market
        or "When Will the Fight End" in market
        or "Player To Record" in market
        or "Who Will Score" in market
        or "Anytime Goalscorer" in market
        or "To Score A Goal In Each Period" in market
        or "To Win All Periods" in market
        or "Runs At Fall of 1st Wicket" in market
        or "Any batsman to score" in market
        or "Scorecast" in market
        or "1st Service Game" in market
        or "Highest Individual Score" in market
        or " in Over 1?" in market
        or "Odd/Even Runs in Over" in market
        or "Most Runs In A Single Over" in market
        or "Race To " in market  # TODO - can be arbed
        or "Record A Shutout?" in market  # TODO - can be arbed
        or "Win At Least One Set" in market  # TODO - can be arbed
        or "Wicket in Over " in market  # TODO - can be arbed
    ):
        return ""

    market_lookup = MARKET_MAP.get(market.lower())
    if market_lookup is not None:
        # logger.info(f"Mapping market: '{market.lower()}': '{market_lookup}'")
        return market_lookup
    if "Alternate Total " in market:
        return const.Market.TOTAL
    if "Alternate Puckline " in market:
        return const.Market.SPREAD
    if " 1st Period Total" in market:
        parts = market.split("1st Period Total")
        output = f"Total - {clean_name(parts[0].strip(), sport)}"
        return output
    if "Total Shots On Goal -" in market:
        parts = market.split(" - ")
        output = f"Total Shots On Goal - {clean_name(parts[1].strip(), sport)}"
        return output
    if "Shots On Goal" in market:
        parts = market.split("Shots On Goal")
        output = f"Total Shots On Goal - {clean_name(parts[0].strip(), sport)}"
        return output
    if "Total Saves -" in market:
        parts = market.split(" - ")
        output = f"Total Saves - {clean_name(parts[1].strip(), sport)}"
        return output
    if "Total Corners O/U -" in market:
        parts = market.split(" - ")
        output = f"Total Corners - {clean_name(parts[1].strip(), sport)}"
        return output
    if "Total Bookings O/U -" in market:
        parts = market.split(" - ")
        output = f"Total Bookings - {clean_name(parts[1].strip(), sport)}"
        return output
    if "Total Offsides -" in market:
        parts = market.split(" - ")
        output = f"Total Offsides - {clean_name(parts[1].strip(), sport)}"
        return output
    if "Total Attempts -" in market:
        parts = market.split(" - ")
        output = f"Total Attempts - {clean_name(parts[1].strip(), sport)}"
        return output
    if "Total Attempts On-Target -" in market:
        parts = market.split(" - ")
        output = f"Total Attempts On-Target - {clean_name(parts[1].strip(), sport)}"
        return output
    if "Total Tackles -" in market:
        parts = market.split(" - ")
        output = f"Total Tackles - {clean_name(parts[1].strip(), sport)}"
        return output
    if "Total Passes -" in market:
        parts = market.split(" - ")
        output = f"Total Passes - {clean_name(parts[1].strip(), sport)}"
        return output
    if "to keep a clean sheet" in market:
        parts = market.split("to keep a clean sheet")
        output = f"{clean_name(parts[0].strip(), sport)} - clean sheet"
        return output
    if "to record a shutout win" in market:
        parts = market.split("to record a shutout win")
        output = f"{clean_name(parts[0].strip(), sport)} - shutout win"
        return output
    if (
        'total points -' in market.lower()
        or "total goals o/u -" in market.lower()  # Soccer
        or "total points o/u -" in market.lower()  # Basketball
        or "total sets o/u -" in market.lower()  # Tennis
        or "total games o/u -" in market.lower()  # Tennis
    ):
        # Team total points - need to normalize team names
        # Split on first dash
        parts = market.split(" - ", 1)
        output = f"Total - {clean_name(parts[1].strip(), sport)}"
        return output
    if "1st Period Total" in market:
        parts = market.split("1st Period Total", 1)
        output = f"Total - {clean_name(parts[0].strip(), sport)}"
        return output
    if "to score in both halves" in market:
        parts = market.split("to score in both halves")
        output = f"{clean_name(parts[0].strip(), sport)} - score both halves"
        return output
    if "Over/Under" in market and "Goals" in market:
        # Betonline alt lines
        return const.Market.TOTAL

    if market.lower() in _MONEYLINE_MATCHES or "3-way" in market.lower() or "money line" in market.lower():
        # logger.info(f"Mapping market: '{market.lower()}': 'MoneyLine'")
        return const.Market.MONEYLINE
    if market.lower() in _POINT_SPREAD_MATCHES or "spread" in market.lower():
        # logger.info(f"Mapping market: '{market.lower()}': 'Spread'")
        return const.Market.SPREAD
    if (
        market.lower() in _TOTAL_MATCHES
        or "total" in market.lower()
    ):
        # logger.info(f"Mapping market: '{market.lower()}': 'Total'")
        return const.Market.TOTAL
    if verbose:
        logger.warn(f"Warning: Couldn't match market: '{market}'")
    return ""


def clean_league_name(league: str) -> str:
    return (
        league
        .replace("- Women", "")
        .replace(" - ", " ")
    ).strip()


def build_js_request(url, headers: dict, payload: dict) -> str:
    jsrequest = "var xhr = new XMLHttpRequest();\n"
    jsrequest += f"xhr.open('POST', '{url}', false);\n"
    for k, v in headers.items():
        jsrequest += f"xhr.setRequestHeader('{k}', '{v}');\n"
    param_str = json.dumps(payload).replace(" ", "")
    jsrequest += f"xhr.send('{param_str}');\n"
    jsrequest += "return xhr.response;"
    return jsrequest

