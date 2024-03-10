import json
import os
import re

from unidecode import unidecode

from src import leagues
from src import const
from src.bet import logger
from src.market_map import MARKET_MAP

_HOME = os.path.expanduser("~")
_DOWNLOADS = os.path.join(_HOME, "Downloads/")
_ALL_COOKIES_FILEPATH = os.path.join(_DOWNLOADS, "all_cookies.txt")
_SPORTS_WITHOUT_TEAM_NAMES = [
    leagues.Sport.TENNIS,
    leagues.Sport.TABLE_TENNIS,
    leagues.Sport.MMA,
    leagues.Sport.BOXING,
]

# Map weird team names
_SPECIAL_TEAM_MAP = {
    "Cal Riverside": "UC Riverside",
    "Cal Santa Barbara": "UC Santa Barbara",
    "Cal State Fullerton": "CSU Fullerton",
    "Cal State Northridge": "CSU Northridge",
    "Cal State Sacramento": "CSU Sacramento",
    "Cal State Bakersfield": "CSU Bakersfield",
    "Cal State Long Beach": "CSU Long Beach",
    "Cal State Los Angeles": "CSU Los Angeles",
    "Cal State San Bernardino": "CSU San Bernardino",
    "Cal State San Marcos": "CSU San Marcos",
    "Cal State Stanislaus": "CSU Stanislaus",
    "Connecticut Huskies": "Connecticut",
    "East Tenn State": "East Tennessee State",
    "Florida Intl": "Florida International",
    "Gardner-Webb": "Gardner Webb",
    "HV 71": "HV71",
    "Illinois Fighting Illini": "Illinois",
    "Kansas Jayhawks": "Kansas",
    "Miami Hurricanes": "Miami",
    "Michigan Wolverines": "Michigan",
    "Michigan State Spartans": "Michigan State",
    "Minnesota Golden Gophers": "Minnesota",
    "Mississippi Rebels": "Mississippi",
    "Mt. St. Mary's": "Mount St Marys",
    "NC Asheville": "Asheville",
    "Pittsburgh Panthers": "Pittsburgh",
    "Rice Owls": "Rice",
    "San Diego State Aztecs": "San Diego State",
    "San Diego Toreros": "San Diego",
    "San Francisco Dons": "San Francisco",
    "San Jose State Spartans": "San Jose State",
    "South Carolina Gamecocks": "South Carolina",
    "South Florida Bulls": "South Florida",
    "Southern California Trojans": "Southern California",
    "Tennessee Volunteers": "Tennessee",

}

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
        return name.title()
    return _get_last_name_only(name)


def clean_name(name: str, sport: leagues.Sport) -> str:
    """Clean name for DB and for comparisons across books."""
    special_name = _SPECIAL_TEAM_MAP.get(name)
    if special_name:
        # Special case where the whole name gets removed...
        return special_name
    if name[-4:] == " Alt":
        name = name[:-4]
    name = (
        unidecode(name.lower())
        .replace("(ca)", "")
        .replace("(women)", "")
        .replace("(corners)", "")
        .replace("(wom)", "")
        .replace(".", "")
        .replace("lfc ", "")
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
        .replace(" basket", "")
        .replace("-", " ")
    ).strip()

    if sport in _SPORTS_WITHOUT_TEAM_NAMES:
        return _clean_doubles_name(name)

    for i in range(2):
        if len(name) > 2 and name[-2] == " ":
            name = name[:-2]
        if len(name) > 3 and name[2] == " ":
            name = name[3:].strip()
        if len(name) > 3 and name[:3].lower() in [
            "ifk", "kks", "rsb", "ssv", "tsg", "uts",
            "vfb", "utd", "zkk", "bbk",
        ]:
            name = name[3:].strip()
        if len(name) > 3 and name[-3] == " ":
            name = name[:-3].strip()
        if len(name) > 3 and name[-3:].lower() in [
            "afc", "iii", "(r)", "u19", "u20", "u21", "u22", "u23",
            "ulf", "l1h", "l1q", "l2q", "l3q", "(w)", "bbk",
        ]:
            name = name[:-3].strip()
    name = re.sub(r"[^A-Za-z ]+", "", name).title().strip()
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
        not period
        or period.lower() in ["game", "match", "regulation time", "bout", "game lines"]
        or "regulation" in period
    ):
        return "Game"
    if (
        period.lower() in ["1st half", "1st set", "first half"]
        or "1st half" in period.lower() or "first half" in period.lower()
    ):
        return "1H"
    if (
        period.lower() in ["2nd half", "2nd period", "2nd set", "second half"]
        or "2nd half" in period.lower() or "second half" in period.lower()
    ):
        return "2H"
    if (
        period.lower() in ["q1", "1st quarter", "first quarter", "first set", "s1", "first period", "p1", "1st period"]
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
        period.lower() in ["q2", "2nd quarter", "second quarter", "second set", "s2", "second period", "p2", "2nd period"]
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
        or "Race To " in market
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

