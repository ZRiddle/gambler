import json
import os
import re
from typing import Union
import requests
from unidecode import unidecode

from src import leagues
from src import const
from src.bet import logger
from src.bet.utils import yellow
from src.utils import MARKET_MAP, MATCHES_TO_REMOVE, NAME_MAP, SPECIAL_TEAM_MAP, LEAGUE_NAME_MAP

_HOME = os.path.expanduser("~")
_DOWNLOADS = os.path.join(_HOME, "Downloads/")
_ALL_COOKIES_FILEPATH = os.path.join(_DOWNLOADS, "all_cookies.txt")
SPORTS_WITHOUT_TEAM_NAMES = [
    leagues.Sport.BADMINTON,
    leagues.Sport.BOXING,
    leagues.Sport.BOWLING,
    leagues.Sport.DARTS,
    leagues.Sport.GOLF,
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


def replace_word(phrase: str, old: str, new: str = "", flags=re.IGNORECASE) -> str:
    """Remove word from phrase."""
    # Don't apply if it will make the phrase the empty string
    if new == "" and len(phrase) == len(old):
        return phrase

    pattern = r'(^|\s){}($|\s)'.format(re.escape(old))
    replacement = r'\1{}\2'.format(new)
    return re.sub(pattern, replacement, phrase, flags=flags).strip()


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
        return name.strip().title()
    names = [x.strip() for x in name.strip().split(" ") if x.strip()]
    if len(names[-1]) > 1 and names[-1].lower() not in ["jr", "sr", "ii", "iii", "iv"]:
        return names[-1].title()
    if len(names) > 2 and len(names[-2]) == 1:
        if len(names) > 3 and len(names[-3]) == 1:
            return names[-4].title()
        return names[-3].title()
    return names[-2].title()


def _clean_doubles_name(name: str) -> str:
    """Clean doubles name to last names only.

    input:  "Gonzalez M / Molteni A"
    output: "Gonzalez & Molteni"
    """
    name = name.replace("//", "/")
    if "/" in name:
        p1, p2 = name.strip().split("/")
        p1 = _get_last_name_only(p1).strip()
        p2 = _get_last_name_only(p2).strip()
        # Alphabetize the names, so they're always in the same order
        return f"{min(p1, p2)} & {max(p1, p2)}"
    if "&" in name:
        p1, p2 = name.strip().split("&")
        p1 = _get_last_name_only(p1).strip()
        p2 = _get_last_name_only(p2).strip()
        return f"{min(p1, p2)} & {max(p1, p2)}"
    # Assume it's just 1 name
    return _get_last_name_only(name)


def clean_name(name: str, sport: leagues.Sport) -> str:
    """Clean name for DB and for comparisons across books."""
    # Remove "(X Games)" if at end of name
    # i.e. "Away Goals (5 Games)" -> "Away Goals"
    if name.endswith(" Games)"):
        name = name.split("(")[0].strip()
    name = (
        name
        .replace("Alexander Slater", "Alexander Stater")
        .replace(" 1st Quarter", "")
        .replace(" Game 1", "")
        .replace(" Game 2", "")
        .replace(" - Game #1", "")
        .replace(" - Game #2", "")
    )
    name = unidecode(name.replace(".", "").replace("1", "")).strip()
    special_name = SPECIAL_TEAM_MAP.get(name)
    if special_name:
        # Special cases where we need to map the name
        return special_name.strip()
    # Map special names
    # Keep dashes in for 1 iteration
    for match in MATCHES_TO_REMOVE:
        name = replace_word(name, match, "").lower()
    name = name.replace("-", " ")
    for old, new in NAME_MAP.items():
        name = replace_word(name, old, new)
    for match in MATCHES_TO_REMOVE:
        name = replace_word(name, match, "").lower()
    name = name.lower().strip()

    if sport in SPORTS_WITHOUT_TEAM_NAMES:
        return _clean_doubles_name(name)

    for i in range(2):
        if len(name) > 2 and name[-2] == " ":
            name = name[:-2].strip()
        if len(name) > 3 and name[2] == " " and name[:2] not in ["st", "nc", "no"]:
            name = name[3:].strip()
        if len(name) > 3 and name[-3] == " " and name[-2:] not in ["st", "nc", "no"]:
            name = name[:-3].strip()
    name = re.sub(r"[^A-Za-z ]+", "", name).title().strip()
    if name == "Tie":
        return "Draw"
    name = re.sub(r"\s+", " ", name).strip()
    # Check name map again
    special_name = SPECIAL_TEAM_MAP.get(name)
    if special_name:
        # Special cases where we need to map the name
        return special_name.strip()
    return name.strip()


def clean_event_name(event: str, sport: leagues.Sport) -> str:
    """Clean event name for DB."""
    sep = " vs "
    if " @ " in event:
        sep = " @ "
        away, home = event.split(sep)
    else:
        home, away = event.split(sep)
    return f"{clean_name(home, sport)} vs {clean_name(away, sport)}"


def clean_period_name(period: str, verbose: bool = True) -> str:
    """Clean period name for DB."""
    period = period.replace("Live", "").replace("live", "").strip()
    if (
        "regulation" in period.lower() or period.lower() in ["80 mins"]
        or "(Regular Time)" in period
        or "(Reg. Time Only)" in period
        or "(OT not Inc)" in period
    ):
        return "Reg"
    if (
        not period
        or period.lower() in ["game", "match", "bout", "game lines", "match winner"]
        or "(Inc. OT & Pen)" in period
        or "(incl. overtime and bullets)" in period
        or "(Inc. OT)" in period
    ):
        return "Game"
    if (
        period.lower() in ["1st half", "1st set", "first half"]
        or "1st half" in period.lower()
        or "first half" in period.lower()
        or "frame 1" in period.lower()
        or "first 5 innings" in period.lower()
        or "1st 5 innings" in period.lower()
        or "5 inning line" in period.lower()
    ):
        return "1H"
    if (
        period.lower() in ["2nd half", "second half"]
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
        or "1st inning" in period.lower()
    ):
        return "Q1"
    if (
        period.lower() in [
            "q2", "2nd quarter", "second quarter", "second set", "s2", "second period",
            "p2", "2nd period", "2nd inning", "2nd",
        ]
        or "2nd quarter" in period.lower()
        or "2nd period" in period.lower()
        or "second quarter" in period.lower()
        or "2nd set" in period.lower()
    ):
        return "Q2"
    if (
        period.lower() in [
            "q3", "3rd quarter", "third quarter", "third set", "s3", "third period", "p3", "3rd period", "3rd",
            "3rd inning",
    ]
        or "3rd quarter" in period.lower()
        or "3rd period" in period.lower()
        or "third quarter" in period.lower()
        or "3rd set" in period.lower()
    ):
        return "Q3"
    if (
        period.lower() in ["q4", "4th quarter", "fourth quarter", "4th inning"]
        or "4th quarter" in period.lower()
        or "fourth quarter" in period.lower()
        or "4th set" in period.lower()
    ):
        return "Q4"
    if "5th set" in period.lower() or "5th period" in period.lower() or period.lower() in [
        "5th inning",
    ]:
        return "Q5"
    if verbose:
        logger.info(yellow(f"Warning: Couldn't match period: '{period}'"))
    return "Game"


def clean_market(market: str, sport: leagues.Sport, verbose: Union[bool, int] = True) -> str:
    """Clean market name for DB."""
    if market[:2] == "# ":
        market = market[2:]
    if (
        "Exact Goals Scored" in market
        or "parlay" in market.lower()
        or "Correct Score Group" in market
        or ("Race To" in market and "Corners" in market)
        or "Top Batsman -" in market
        or "Top Bowler -" in market
        or " Hits+Runs+RBIs" in market
        or "Total Outs Recorded " in market
        or "Result of First Pitch -" in market
        or "Round Group Betting" in market
        or "1st Plate Appearance" in market
        or "When Will the Fight End" in market
        or "player to record" in market.lower()
        or "To Score A Goal / Team To Win" in market
        or "To Score A Goal/Team To Win" in market
        or "Total Powerplay Goals" in market
        or "Who Will Score" in market
        or "- SGP -" in market
        or "Total Passing Touchdowns -" in market
        or "Anytime Goalscorer" in market
        or "To Score A Goal In Each Period" in market
        or "To Win All Periods" in market
        or "Runs At Fall of 1st Wicket" in market
        or "Any batsman to score" in market
        or "Scorecast" in market
        or "2-pointers scored - " in market
        or "3-pointers scored - " in market
        or "Gold Medal Winner" in market
        or "1st score method -" in market
        or "Longest Reception -" in market
        or "First Touchdown Scorer - " in market
        or "break in match" in market.lower()
        or "player centuries " in market.lower()
        or "next 10 minutes - " in market.lower()
        or "Total Aces - " in market
        or "margin of victory" in market.lower()
        or "race to " in market.lower()
        or "Team to be Leading " in market
        or "series correct score after" in market.lower()
        or " Total Breaks of Serve" in market
        or "Total Double Faults - " in market
        or "Time of first goal -" in market
        or "Player Specials -" in market
        or "Set 1 - Game" in market
        or "1st Service Game" in market
        or "Highest Individual Score" in market
        or " in Over 1?" in market
        or " to win all periods" in market.lower()
        or "to score in all periods" in market.lower()
        or "highest scoring period" in market.lower()
        or "all periods " in market.lower()
        or "Exact Total Goals" in market
        or "Total Turnovers" in market
        or "Total Steals" in market
        or "Total Blocks" in market
        or "Total Assists" in market
        or "Total Rebounds" in market
        or "Total Points and" in market
        or "Total Runs In Over " in market
        or "Total Fouls Committed -" in market
        or "- Blocked Shots" in market
        or "Total Goals Against -" in market
        or "- LV @" in market
        or " its+Runs+RBIs" in market
        or "Batsman Total Runs " in market
        or "squares game" in market.lower()
        or "Total Points, " in market
        or "to be Scored in the Match" in market
        or "Total Rebounds and Assists" in market
        or "Total Made 3 Points Shots" in market
        or "Total Runs after Over" in market
        or "Total Sixes" in market
        or "Total Put Outs " in market
        or "Total Fours" in market
        or "Total Wides" in market
        or "Total Run Outs" in market
        or "Player To Score Most" in market
        or "Total Wickets Taken" in market
        or "Odd/Even Total Runs " in market
        or "Total Hits, Runs and RBI" in market
        or "Fantasy Points" in market
        or "UFC Booster " in market
        or "Alternate Passing Yards - " in market
        or "Alternate Passing Touchdowns" in market
        or "Alternate Receiving Yards - " in market
        or "Will There be a Touchdown " in market
        or " Total Targets" in market
        or "Total Sacks -" in market
        or "First Drive Touchdown Scorer - " in market
        or "To Win Both Halves" in market
        or "Number of Touchdowns" in market
        or "Total Tackles and Assists" in market
        or "Alternate Receptions - " in market
        or "Longest Rushing Attempt - " in market
        or "Alternate Rushing Yards - " in market
        or "Total Rushing and Receiving Yards" in market
        or "Total Team Sacks " in market
        or "Total Passing and Rushing Yards" in market
        or "Total Touchdowns - " in market
        or "to win either half" in market.lower()
        or "1st Score Method -" in market
        or "Total Passing Attempts -" in market
        or "Total Completions -" in market
        or "Total Rush Attempts -" in market
        or "Longest Pass Completion -" in market
        or "Total Interceptions Thrown -" in market
        or "Total Kicking Points -" in market
        or "Total Rushing & Receiving Yards" in market
        or "to Score in First" in market
        or "Exact Total Runs" in market
        or " Record a Win?" in market
        or "Player to Record " in market
        or "to record " in market.lower()
        or "top points scorer " in market.lower()
        or "Time of 1st Goal" in market
        or " specials" in market.lower()
        or "both teams to score " in market.lower()
        or " and O/U " in market
        or "Total Outs Recorded " in market
        or "Score In The First " in market
        or "Total Receiving Yards -" in market
        or "Total Rushing Yards -" in market
        or "Total Passing Yards -" in market
        or "Total Walks - " in market
        or "player to have " in market.lower()
        or "Total Number Of Wickets" in market
        or "Odd/Even Runs in Over" in market
        or " To Win A Set" in market
        or " To Win Two Sets" in market
        or " To Win From Behind" in market
        or "Lowest Scoring Quarter" in market
        or "Highest Scoring Quarter" in market
        or "Most Runs In A Single Over" in market
        or "Player to score 1st Touchdown" in market
        or "Player to score last Touchdown" in market
        or "Total Receptions -" in market
        or "Odds to Win ATP" in market
        or "Odds to Win WTA" in market
        or ("Player " in market and "- total offsides" in market)
        or ("Player " in market and "- total fouls" in market)
        or ("Player " in market and "- total assists" in market)
        or ("Player " in market and "- total shots" in market)
        # NFL
        or "Result of First Passing Attempt - " in market
        or "Total Yards on" in market
        or "Total Yards from" in market
        or "What will " in market
        or "to be relegated - " in market.lower()
        or "to be promoted - " in market.lower()
        or "Odds to Win 202" in market

        or "Total Fouls Committed  " in market  # TODO - can be arbed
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
    if "Alternate Team Total " in market:
        parts = market.split("Alternate Team Total ")
        output = f"Total - {clean_name(parts[1].strip(), sport)}"
        return output
    if " 1st Period Total" in market:
        parts = market.split("1st Period Total")
        output = f"Total - {clean_name(parts[0].strip(), sport)}"
        return output
    if " Total Significant Strikes" in market:
        parts = market.split(" Total Significant Strikes")[0]
        output = f"{const.Market.TOTAL_STRIKES} - {clean_name(parts.strip(), sport)}"
        return output
    if " Total Takedowns" in market:
        parts = market.split(" Total Takedowns")[0]
        output = f"{const.Market.TOTAL_TAKEDOWNS} - {clean_name(parts.strip(), sport)}"
        return output
    if "Total Shots On Goal -" in market:
        parts = market.split(" - ")[1]
        output = f"Total Shots On Goal - {clean_name(parts.split('(')[0].strip(), sport)}"
        return output
    if "Shots On Goal" in market:
        parts = market.split("Shots On Goal")[1]
        output = f"Total Shots On Goal - {clean_name(parts.split('(')[0].strip(), sport)}"
        return output
    if "Total 180s O/U -" in market:
        parts = market.split(" - ")
        output = f"Total 180s - {clean_name(parts[1].strip(), sport)}"
        return output
    if "Total Saves -" in market:
        parts = market.split(" - ")[1]
        output = f"Total Saves - {clean_name(parts.split('(')[0].strip(), sport)}"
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
        or "total runs o/u -" in market.lower()  # Baseball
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
    if " To Score" in market:
        parts = market.split(" To Score")
        output = f"{clean_name(parts[0].strip(), sport)} - {const.Market.RUN_SCORED_BOOL}"
        return output
    if "Total Strikeouts -" in market:
        parts = market.split(" - ")[1]
        output = f"{const.Market.TOTAL_STRIKEOUTS} - {clean_name(parts.split('(')[0].strip(), sport)}"
        return output
    if "Total Pitcher Walks -" in market:
        parts = market.split(" - ")[1]
        output = f"{const.Market.TOTAL_PITCHER_WALKS} - {clean_name(parts.split('(')[0].strip(), sport)}"
        return output
    if "Total Earned Runs -" in market:
        parts = market.split(" - ")[1]
        output = f"{const.Market.TOTAL_EARNED_RUNS} - {clean_name(parts.split('(')[0].strip(), sport)}"
        return output
    if "Total Hits Allowed -" in market:
        parts = market.split(" - ")[1]
        output = f"{const.Market.TOTAL_HITS_ALLOWED} - {clean_name(parts.split('(')[0].strip(), sport)}"
        return output
    if "Total Hits -" in market:
        parts = market.split(" - ")[1]
        output = f"{const.Market.TOTAL_HITS} - {clean_name(parts.split('(')[0].strip(), sport)}"
        return output
    if "Total Bases -" in market:
        parts = market.split(" - ")[1]
        output = f"{const.Market.TOTAL_BASES} - {clean_name(parts.split('(')[0].strip(), sport)}"
        return output
    if "Total Pitcher Outs -" in market:
        parts = market.split(" - ")[1]
        output = f"{const.Market.TOTAL_PITCHER_OUTS} - {clean_name(parts.split('(')[0].strip(), sport)}"
        return output

    # Add market to `data/markets.txt`
    with open("data/markets.txt", "a") as f:
        f.write(f"{market}\n")
    if verbose > -1:
        logger.warn(yellow(f"Warning: Couldn't match market: '{market}'"))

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
        logger.warn(yellow(f"Warning: Couldn't match market: '{market}'"))
    return ""


def clean_league_name(league: str) -> str:
    league_fixed = (
        unidecode(league)
        .replace(".", "")
        .replace("First", "1st")
        .replace("Second", "2nd")
        .replace(" One", " 1")
        .replace(" Two", " 2")
        .replace("1 Bundesliga", "Bundesliga 1")
        .replace("2 Bundesliga", "Bundesliga 2")
        .replace("South West", "Southwest")
        .replace("SuperLiga", "Superliga")
        .replace("- Men", "")
        .replace("- Women", "")
        .replace(" Singles", "")
        .replace(" Doubles", "")
        .replace(" SF", "")  # Tennis ending
        .replace(",", "")
        .replace(" - ", " ")

        # Bad prefixes
        .replace("ATP ", "")
        .replace("Challenger ", "")
        .replace("CONMEBOL ", "")
        .replace("EHF ", "")
        .replace("WTA ", "")
        .replace("125k ", "")
        .replace("125K ", "")
        .replace("125 ", "")

        # Bad suffixes
        .replace(" Qualifiers", "")
        .replace(" Qualifications", "")
        .replace(" Qualification", "")
        .replace(" Qualifying", "")
        .replace("QF", "")
        .replace(" Clausura", "")
        .replace(" Corners", "")
        .replace(" Bookings", "")
        .replace(" Games", "")
        .replace(" Points", "")
        .replace(" Hits+Runs+Errors", "")

        # Mappings
        .replace("Europe Euroleague", "Euroleague")
        .replace("Femenina", "Women")
        .replace("Feminine Division 1", "Division 1 Women")
        .replace(" Copa", " Cup")
        .replace(" Coupe", " Cup")
        .replace(" Kupa", " Cup")
        .replace(" Kupasi", " Cup")
        .replace(" K-League", " K League")
        .replace(" Oro", " Gold")
        .replace("Professional", "Pro")

        # Country names
        .replace("Arabian", "Arabia")
        .replace("Argentinian", "Argentina")
        .replace("Australian", "Australia")
        .replace("Austrian", "Austria")
        .replace("Bahraini", "Bahrain")
        .replace("Belgian", "Belgium")
        .replace("Bolivian", "Bolivia")
        .replace("Brazilian", "Brazil")
        .replace("Bulgarian", "Bulgaria")
        .replace("Canadian", "Canada")
        .replace("Chilean", "Chile")
        .replace("Chinese", "China")
        .replace("Czech Republic", "Czech")
        .replace("Czech Republic Republic", "Czech")
        .replace("Colombian", "Colombia")
        .replace("Croatian", "Croatia")
        .replace("Cypriot", "Cyprus")
        .replace("Danish", "Denmark")
        .replace("Ecuadorian", "Ecuador")
        .replace("Egyptian", "Egypt")
        .replace("English", "England")
        .replace("Estonian", "Estonia")
        .replace("Finnish", "Finland")
        .replace("French", "France")
        .replace("German ", "Germany ")
        .replace("Greek", "Greece")
        .replace("Hungarian", "Hungary")
        .replace("Icelandic", "Iceland")
        .replace("Indian", "India")
        .replace("India India", "India")
        .replace("Indonesian", "Indonesia")
        .replace("International National", "International")
        .replace("Iranian", "Iran")
        .replace("Irish", "Ireland")
        .replace("Italian", "Italy")
        .replace("Japanese", "Japan")
        .replace("Korean", "Korea")
        .replace("Korea Republic", "South Korea")
        .replace("Kuwaiti", "Kuwait")
        .replace("Latvian", "Latvia")
        .replace("Lithuanian", "Lithuania")
        .replace("Malaysian", "Malaysia")
        .replace("Mexican", "Mexico")
        .replace("Moroccan", "Morocco")
        .replace("Netherlands", "Dutch")
        .replace("Norwegian", "Norway")
        .replace("Peruvian", "Peru")
        .replace("Polish", "Poland")
        .replace("Portuguese", "Portugal")
        .replace("Romanian", "Romania")
        .replace("Russian", "Russia")
        .replace("Scottish", "Scotland")
        .replace("Serbian", "Serbia")
        .replace("Slovakian", "Slovakia")
        .replace("Slovenian", "Slovenia")
        .replace("South African", "South Africa")
        .replace("Spanish", "Spain")
        .replace("Swedish", "Sweden")
        .replace("Swiss", "Switzerland")
        .replace("Turkish", "Turkey")
        .replace("Turkiye", "Turkey")
        .replace("Ukrainian", "Ukraine")
        .replace("United States USA", "United States")
        .replace("Uruguayan", "Uruguay")
        .replace("Venezuelan", "Venezuela")
        .replace("Vietnamese", "Vietnam")
        .replace("Wales", "Welsh")
        .replace("  ", " ")
    ).strip()

    # If one of these is in the league name, then that is the name.
    # ex: 'Strasbourg France' -> 'Strasbourg'
    league_subnames = [
        "Argentina Liga Nacional",
        "Austria Regionalliga",
        "Brazil Cup",
        "Cage Warriors",
        "CFFC",
        "Chile Primera Division",
        "Chile Segunda Division",
        "CPBL",
        "Egypt 2nd Division",
        "El Salvador Primera Division",
        "FIFA World Cup",
        "Finland Kakkonen",
        "France LNB",
        "France Open",
        "Francavilla",
        "Germany Oberliga",
        "Germany Regional Cup",
        "Guatemala Liga Nacional",
        "Italy Serie C",
        "Italy Primavera 2",
        "ITF",
        "LFA",
        "Makarska",
        "Mexico Liga de Expansion",
        "Mexico Liga Premier",
        "Mexico U23 League",
        "Nations League",
        "NPB",
        "Oeiras",
        "Olympic",
        "Oktagon",
        "Ostrava",
        "Paraguay Primera Division",
        "PFL",  # Pro Fighters League
        "Porto Alegre",
        "Saint Malo",
        "Shenzhen",
        "Strasbourg",
        "UFC",
        "Unified MMA",
        "USL League 1",
        "Wimbledon",
    ]
    for subname in league_subnames:
        if subname in league_fixed:
            return subname
    # Remove round indicators at the end like " R16"
    league_fixed = re.sub(r" R\d+$", "", league_fixed)

    # Dedup the first 2 words if they are the same
    # . i.e. "Bulgaria Bulgaria Cup" -> "Bulgaria Cup"
    parts = league_fixed.split(" ")
    if len(parts) > 1 and parts[0] == parts[1]:
        league_fixed = " ".join(parts[1:])

    if league_fixed in LEAGUE_NAME_MAP:
        return LEAGUE_NAME_MAP[league_fixed]
    if league_fixed.endswith(" Men"):
        league_fixed = league_fixed[:-4]

    if league_fixed.endswith(" Women"):
        league_fixed = league_fixed[:-6]
    if league_fixed[-2:] == " -":
        league_fixed = league_fixed[:-2]
    return league_fixed


def build_js_request(url, headers: dict, payload: dict) -> str:
    jsrequest = "var xhr = new XMLHttpRequest();\n"
    jsrequest += f"xhr.open('POST', '{url}', false);\n"
    for k, v in headers.items():
        jsrequest += f"xhr.setRequestHeader('{k}', '{v}');\n"
    param_str = json.dumps(payload).replace(" ", "")
    jsrequest += f"xhr.send('{param_str}');\n"
    jsrequest += "return xhr.response;"
    return jsrequest


def send_post_request(url, headers: dict, payload: dict) -> str:
    response = requests.post(url, headers=headers, json=payload)
    return response.text
