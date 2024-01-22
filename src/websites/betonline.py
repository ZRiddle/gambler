
import datetime as dt
import time
from typing import List, Union
import requests

from src import leagues, odds
from src.betting_data import BettingData
from src.websites.core import SiteBaseClass
from src.websites import utils

SITE_NAME = "betonline"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/75.0.3770.142 Safari/537.36",
    "Dnt": "1",
    "Gsetting": "bolnasite",
}

CONTEST_URL = "https://api-offering.betonline.ag/api/offering/Sports/get-contests-by-contest-type"
LEAGUE_URL = "https://api-offering.betonline.ag/api/offering/Sports/offering-by-league"
SCHEDULE_TEXT_URL = "https://api-offering.betonline.ag/api/offering/Sports/offering-by-scheduletext"
TOURNAMENT_URL = "https://ultraplay.betonline.ag/api/bettingfeed/preview/markets/bytournament?LangCode=en-US&TournamentId={}"
EVENTS_URL = "https://ultraplay.betonline.ag/api/bettingfeed/prematch/events?LangCode=en-US"

BASE_PAYLOAD = {
    "ScheduleText": None,
    "filterTime": 0,
}

_MMA_MARKETS = ["octagon-54", "ufc-297", "ufc-298", "uae-warriors-46", "unified-mma-55"]
_AUSTRALIAN_OPEN_MARKETS = [
    "australian-open-men",
    "australian-open-women",

]

PAYLOAD_BY_MARKET = {
    leagues.Sport.BASKETBALL: {
        "Sport": "basketball",
        "League": "nba",
    },
    leagues.POLITICS: {
        "ContestType": "us-election",
        "ContestType2": "trump-indictment",
    },
    leagues.Sport.HOCKEY: {
        "Sport": "hockey",
        "League": "nhl",
    },
    "octagon-54": {
        "League": "mma",
        "ScheduleText": "octagon-54",
        "Sport": "martial-arts",
    },
    "ufc-297": {
        "League": "mma",
        "ScheduleText": "ufc-297",
        "Sport": "martial-arts",
    },
    "ufc-298": {
        "League": "mma",
        "ScheduleText": "ufc-298",
        "Sport": "martial-arts",
    },
    "uae-warriors-46": {
        "League": "mma",
        "ScheduleText": "uae-warriors-46",
        "Sport": "martial-arts",
    },
    "unified-mma-55": {
        "League": "mma",
        "ScheduleText": "unified-mma-55",
        "Sport": "martial-arts",
    },
    "australian-open-men": {
        "League": "australian-open-men",
        "ScheduleText": "men's-singles",
        "Sport": "tennis",
    },
    "australian-open-women": {
        "League": "australian-open-women",
        "ScheduleText": "women's-singles",
        "Sport": "tennis",
    }
}


def _get_payload(league: str) -> dict:
    output = {}
    output.update(BASE_PAYLOAD)
    output.update(PAYLOAD_BY_MARKET[league])
    return output


def _parse_market_line_odds(game_data: dict) -> List[tuple]:
    output = [
        (
            "Point Spread",
            game_data["AwayTeam"],
            game_data["AwayLine"]["SpreadLine"]["Point"],
            game_data["AwayLine"]["SpreadLine"]["Line"],
        ),
        (
            "Point Spread",
            game_data["HomeTeam"],
            game_data["HomeLine"]["SpreadLine"]["Point"],
            game_data["HomeLine"]["SpreadLine"]["Line"],
        ),
        ("MoneyLine", game_data["AwayTeam"], None, game_data["AwayLine"]["MoneyLine"]["Line"]),
        ("MoneyLine", game_data["HomeTeam"], None, game_data["HomeLine"]["MoneyLine"]["Line"]),
        (
            "Total",
            "Over",
            game_data["TotalLine"]["TotalLine"]["Point"],
            game_data["TotalLine"]["TotalLine"]["Over"]["Line"]),
        (
            "Total",
            "Under",
            game_data["TotalLine"]["TotalLine"]["Point"],
            game_data["TotalLine"]["TotalLine"]["Under"]["Line"],
        ),
    ]
    return output


def _fix_name(name: str) -> str:
    """Fix names like: Khachanov, Karen -> Karen Khachanov"""
    if "," in name:
        last, first = name.split(",")
        return f"{first.strip()} {last.strip()}"
    return name


def _get_event(game, league: Union[str, leagues.Sport]):
    if league in _MMA_MARKETS + _AUSTRALIAN_OPEN_MARKETS + [leagues.Sport.TENNIS]:
        return f"{_fix_name(game['HomeTeam'])} vs {_fix_name(game['AwayTeam'])}"
    return f"{game['AwayTeam']} @ {game['HomeTeam']}"


def _parse_json_data(json_data: dict, league: Union[str, leagues.Sport]) -> List[dict]:
    output = []
    if json_data is None or json_data["GameOffering"] is None:
        return output
    for game in json_data["GameOffering"]["GamesDescription"]:
        parsed_data = _parse_market_line_odds(game["Game"])
        for row in parsed_data:
            if row[3] in ["0", 0, None]:
                # This means it isn't a valid bet
                continue
            new_line = {
                "league": league,
                "event": _get_event(game["Game"], league),
                "market": row[0],
                "line": row[1],
                "value": row[2],
                "odds": row[3],
                "last_modified": None,
                "start_time": game["Game"]["WagerCutOff"],

                "group_id": 0,
                "event_id": 0,
                "line_id": 0,
            }
            output.append(new_line)
    return output


def _fetch_tournament_info(filter_days: int = 1):
    time.sleep(0.25)
    resp = requests.get(EVENTS_URL, headers=HEADERS)
    tournament_data = resp.json()

    map_tournament_to_league = {}
    event_info = {}

    # Limit to tournaments within 1.5days
    filter_date = (dt.datetime.now() + dt.timedelta(days=filter_days)).strftime("%Y-%m-%dT%H:%M:%S")

    for row in tournament_data:
        if row["DateOfMatch"] < filter_date:
            map_tournament_to_league[row["Tournament"]["ID"]] = row["Category"]["Name"]
            event_info[row["ID"]] = {
                "name": row["Name"].replace(" - ", " vs "),
                "date": row["DateOfMatch"],
            }

    return map_tournament_to_league, event_info


def _parse_tournament_data(
    json_data: dict,
    league: Union[str, leagues.Sport],
    event_info: dict,
    map_tournament_to_league: dict,
) -> List[dict]:
    output = []
    for row in json_data:
        if row["ID"] not in event_info:
            continue
        name = event_info[row["ID"]]["name"]
        start_date = event_info[row["ID"]]["date"]
        for bet in row["ActiveOdds"]:
            decimal_odds = float(bet["Value"])
            if decimal_odds <= 1.001:
                # This means it isn't a valid bet
                continue
            line = bet["Title"]
            value = bet["TitleSuffix"]
            if line in ["Over", "Under"]:
                market = "Total"
            elif value in ["", None]:
                market = "MoneyLine"
            else:
                market = "Point Spread"

            new_line = {
                "sport": league,
                "league": map_tournament_to_league.get(row["ID"], league),
                "event": utils.clean_esports_name(name),
                "market": market,
                "line": utils.clean_esports_name(line),
                "value": value,
                "odds": odds.decimal_to_american(decimal_odds),
                "last_modified": None,
                "start_time": start_date,

                "group_id": 0,
                "event_id": 0,
                "line_id": 0,
            }
            output.append(new_line)
    return output


class BetOnline(SiteBaseClass):
    def __init__(self):
        super().__init__(SITE_NAME)

    def fetch_data(self, league: Union[str, leagues.Sport]) -> List[BettingData]:
        if league in leagues.ESPORTS_LEAGUES:
            return self._fetch_all_tournament_data(league)
        if league == leagues.Sport.TENNIS:
            data = []
            for l in _AUSTRALIAN_OPEN_MARKETS:
                data.extend(self._fetch_data(l, SCHEDULE_TEXT_URL))
            self.data = data
            return self.data
        if league == leagues.Sport.MMA:
            data = []
            for l in _MMA_MARKETS:
                data.extend(self._fetch_data(l, SCHEDULE_TEXT_URL))
            self.data = data
            return self.data
        return self._fetch_data(league, LEAGUE_URL)

    def _fetch_all_tournament_data(self, league: Union[str, leagues.Sport]) -> List[BettingData]:
        data = []
        map_tournament_to_league, event_info = _fetch_tournament_info()
        if league == leagues.Sport.ESPORTS:
            tournament_ids = list(map_tournament_to_league.keys())
        else:
            tournament_ids = [k for k, v in map_tournament_to_league.items() if v == league]

        for t_id in tournament_ids:
            data.extend(self._fetch_tournament_data(league, t_id, event_info, map_tournament_to_league))
        self.data = data
        return self.data

    def _fetch_tournament_data(
        self,
        league: Union[str, leagues.Sport],
        tournament_id: int,
        event_info: dict,
        map_tournament_to_league: dict,
    ) -> List[BettingData]:
        url = TOURNAMENT_URL.format(tournament_id)
        resp = requests.get(url, headers=HEADERS)

        if not resp.ok:
            # TODO handle errors
            print(f"Response Not okay: {resp.reason}")
            pass

        json_data = resp.json()
        parsed_data = _parse_tournament_data(json_data, league, event_info, map_tournament_to_league)
        data = [BettingData.from_dict(res) for res in parsed_data]
        self.data = data
        return self.data

    def _fetch_data(self, league: str, url: str) -> List[BettingData]:
        time.sleep(0.25)
        try:
            payload = _get_payload(league)
        except:
            print(f"BetOnline not setup for league={league}")
            return []
        resp = requests.post(url, json=payload, headers=HEADERS)

        if not resp.ok:
            # TODO handle errors
            print(f"Response Not okay: {resp.reason}")
            pass
        json_data = resp.json()
        parsed_data = _parse_json_data(json_data, league)
        data = [BettingData.from_dict(res) for res in parsed_data]
        self.data = data
        return self.data


"""
# Betting data
URL = "https://api-betslip.betonline.ag/betslip/place-bets"
PAYLOAD = {"state":{"lines":[{"eventId":490295683,"marketId":1,"selectionId":686,"periodId":0,"wagerType":2,"overUnder":0,"marketType":0,"source":3}],"straight":{"picks":[{"lineIndex":0,"odds":-165,"points":0,"initialOdds":-165,"initialPoints":0,"toRisk":2.01,"pitcherOption":-1,"useFreePlay":false}]},"parlay":{"picks":[],"toRisk":0},"robin":{"picks":[],"robinOptions":[]},"teaser":{"picks":[]},"ifbet":{"picks":[],"ifBetOptionSelected":0},"reverse":{"picks":[]}},"isConfirmedBet":true,"lineChangeOption":1,"device":3},
HEADERS = {
    "authorization": "Bearer ",
    "dnt": "1",
    "gsetting": "bolnasite",
})
"""


