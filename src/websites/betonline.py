import datetime as dt
import json
import dataclasses as dc
import functools
import time
from typing import List, Optional, Dict
import grequests
import requests
from tqdm import tqdm

from src.proxy import get_smart_proxy_dict
from src.bet.browsers import get_browser, get_new_browser
from src.const import TQDM_BAR_FORMAT
from src import leagues, odds
from src.betting_data import BettingData
from src.websites.core import SiteBaseClass
from src.websites import utils

SITE_NAME = "BetOnline"

HEADERS = {
    "Accept": "application/json",
    "Accept-Encoding": "gzip, deflate, br",
    "Accept-Language": "en-US",
    "Content-Type": "application/json",
    "Dnt": "1",
    "Gsetting": "bolnasite",
    "Origin": "https://sports.betonline.ag",
    "Sec-Ch-Ua": "\"Not A(Brand\";v=\"99\", \"Google Chrome\";v=\"121\", \"Chromium\";v=\"121\"",
    "Sec-Ch-Ua-Mobile": "?0",
    "Sec-Ch-Ua-Platform": "\"macOS\"",
    "Sec-Fetch-Dest": "empty",
    "Sec-Fetch-Mode": "cors",
    "Sec-Fetch-Site": "same-site",
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Utc-Offset": "420",
}

_BASE_SPORT_URL = "https://api-offering.betonline.ag/api/offering/Sports/"

_BASE_URL = "https://sports.betonline.ag/"
WEBSITE_URL = "https://sports.betonline.ag/sportsbook/{sport}/{league}/game/{game_id}"
CONTEST_URL = _BASE_SPORT_URL + "get-contests-by-contest-type2"
LEAGUE_URL = _BASE_SPORT_URL + "offering-by-league"
SCHEDULE_TEXT_URL = _BASE_SPORT_URL + "offering-by-scheduletext"
MENU_URL = _BASE_SPORT_URL + "get-menu"

# For esports
TOURNAMENT_URL = "https://ultraplay.betonline.ag/api/bettingfeed/preview/markets/bytournament?LangCode=en-US&TournamentId={}"
EVENTS_URL = "https://ultraplay.betonline.ag/api/bettingfeed/prematch/events?LangCode=en-US"

_BAD_LEAGUE_MATCHES = [
    "props", "divisions", "conferences", "draft",
    "specials", "outrights", "futures",
]


def _is_bad_league(league_name: str) -> bool:
    for match in _BAD_LEAGUE_MATCHES:
        if match.lower() in league_name.lower():
            return True
    return False


@dc.dataclass
class _MenuLeague:
    sport: leagues.Sport
    league: str
    sport_str: str
    league_str: str
    url: str
    schedule_text: Optional[str] = None
    is_contest: Optional[bool] = False
    has_games: Optional[bool] = False
    num_events: Optional[int] = 0

    @property
    def post_url(self) -> str:
        # if self.is_contest:
        #     return CONTEST_URL
        if self.schedule_text:
            return SCHEDULE_TEXT_URL
        else:
            return LEAGUE_URL

    @property
    def payload(self) -> Dict[str, str]:
        if self.is_contest:
            return {
                "ContestType": self.league_str,
                "ContestType2": self.schedule_text,
                "filterTime": 0,
            }
        output = {
            "Sport": self.sport_str,
            "League": self.league_str,
            "filterTime": 0,
            "Period": -1,
            "ScheduleText": None,
        }
        if self.schedule_text:
            output["ScheduleText"] = self.schedule_text
        return output

    @property
    def league_name(self) -> str:
        if self.schedule_text:
            return f"{self.league} - {self.schedule_text}"
        return self.league


def build_js_request(url, headers: dict, payload: dict) -> str:
    jsrequest = "var xhr = new XMLHttpRequest();\n"
    jsrequest += f"xhr.open('POST', '{url}', false);\n"
    for k, v in headers.items():
        jsrequest += f"xhr.setRequestHeader('{k}', '{v}');\n"
    param_str = json.dumps(payload).replace(" ", "")
    jsrequest += f"xhr.send('{param_str}');\n"
    jsrequest += "return xhr.response;"
    return jsrequest


def _parse_market_line_odds(game_data: dict) -> List[tuple]:
    output = [
        (
            "Point Spread",
            game_data["AwayTeam"],
            game_data["AwayLine"]["SpreadLine"]["Point"],
            game_data["AwayLine"]["SpreadLine"]["Line"],
            game_data["DrawLine"]["MoneyLine"]["Line"] > 0,
        ),
        (
            "Point Spread",
            game_data["HomeTeam"],
            game_data["HomeLine"]["SpreadLine"]["Point"],
            game_data["HomeLine"]["SpreadLine"]["Line"],
            game_data["DrawLine"]["MoneyLine"]["Line"] > 0,
        ),
        ("MoneyLine", game_data["AwayTeam"], None, game_data["AwayLine"]["MoneyLine"]["Line"],
            game_data["DrawLine"]["MoneyLine"]["Line"] > 0,),
        ("MoneyLine", game_data["HomeTeam"], None, game_data["HomeLine"]["MoneyLine"]["Line"],
            game_data["DrawLine"]["MoneyLine"]["Line"] > 0,),
        (
            "Total",
            "Over",
            game_data["TotalLine"]["TotalLine"]["Point"],
            game_data["TotalLine"]["TotalLine"]["Over"]["Line"],
            game_data["DrawLine"]["MoneyLine"]["Line"] > 0,
        ),
        (
            "Total",
            "Under",
            game_data["TotalLine"]["TotalLine"]["Point"],
            game_data["TotalLine"]["TotalLine"]["Under"]["Line"],
            game_data["DrawLine"]["MoneyLine"]["Line"] > 0,
        ),
    ]
    return output


def _fix_name(name: str) -> str:
    """Fix names like: Khachanov, Karen -> Karen Khachanov"""
    if "," in name:
        last, first = name.split(",")
        return f"{last.strip()}"
    # Otherwise assume its first then last
    return name.strip().split(" ")[-1].strip()


def _get_event(game, sport):
    if sport in [leagues.Sport.BOXING, leagues.Sport.MMA, leagues.Sport.TENNIS, leagues.Sport.TABLE_TENNIS]:
        return f"{_fix_name(game['HomeTeam'])} vs {_fix_name(game['AwayTeam'])}"
    return f"{game['AwayTeam']} @ {game['HomeTeam']}"


def _get_link(sport: str, league: str, game_id: int):
    return WEBSITE_URL.format(
        sport=sport.lower().replace(" ", "-"),
        league=league.lower().replace(" ", "%20"),
        game_id=game_id,
    )


def _parse_json_data(json_data: dict, league: _MenuLeague) -> List[dict]:
    output = []
    if (
            json_data is None or
            json_data["GameOffering"] is None or
            json_data["GameOffering"]["GamesDescription"] is None
    ):
        return output
    for game in json_data["GameOffering"]["GamesDescription"]:
        parsed_data = _parse_market_line_odds(game["Game"])
        for row in parsed_data:
            if row[3] in ["0", 0, None]:
                # This means it isn't a valid bet
                continue
            if league.sport in [
                leagues.Sport.BOXING, leagues.Sport.MMA, leagues.Sport.TENNIS, leagues.Sport.TABLE_TENNIS
            ]:
                line = _fix_name(row[1])
            else:
                line = row[1]
            new_line = {
                "sport": league.sport,
                "league": league.league_name,
                "event": _get_event(game["Game"], league.sport),
                "market": row[0],
                "line": line,
                "value": row[2],
                "odds": row[3],
                "has_draw_line": row[4],
                "last_modified": None,
                "start_time": game["Game"]["WagerCutOff"],

                "group_id": 0,
                "event_id": 0,
                "line_id": 0,
                "link": _get_link(
                    json_data["GameOffering"]["Sport"], json_data["GameOffering"]["League"], game["Game"]["GameId"],
                ),
            }
            output.append(new_line)
    return output


_ALL_3_MARKETS = ["Game", "1st Half", "1st Quarter", "1st Period"]
_MONEYLINE_MARKETS = ["Game Winner", "Match Winner"]
_SPREAD_MARKETS = ["Game Spread", "Match Spread"]
_TOTAL_MARKETS = ["Game Totals", "Match Totals"]


def _get_market_name(section: str, market: str) -> str:
    if section in _MONEYLINE_MARKETS or (section == "Game" and market == "Money Line"):
        return "MoneyLine"
    if section in _TOTAL_MARKETS or (section == "Game" and market == "Total"):
        return "Total"
    if section in _SPREAD_MARKETS or (section == "Game" and market in ["Puck Line", "Spread"]):
        return "Point Spread"

    _section = (
        section
        .replace(" ", "")
        .replace("Match Sprefad", "Point Spread")
        .replace("Game Spread", "Point Spread")
    )
    if section in _ALL_3_MARKETS:
        _market = (
            market
            .replace("Money Line", "MoneyLine")
            .replace("Puck Line", "Spread")
            .replace("Spread", "Point Spread")
        )
        return f"{_section} - {_market}"
    return _section


def _get_last_name_only(name: str) -> str:
    """Get last name only for sports like tennis and MMA."""
    if "/" in name:
        # Assume it's a doubles game. Get last name for each player.
        p1, p2 = name.split("/")
        p1 = p1.split(" ")[0]
        p2 = p2.split(" ")[0]
        return f"{p1} & {p2}"
    if "," in name:
        # Assume its Last, First
        return name.strip().split(",")[0].strip()
    # Otherwise assume its first then last
    return name.strip().split(" ")[-1].strip()


def _clean_name(name: str, sport: leagues.Sport) -> str:
    if sport in [leagues.Sport.MMA, leagues.Sport.BOXING, leagues.Sport.TENNIS, leagues.Sport.TABLE_TENNIS]:
        return _get_last_name_only(name.strip())
    return name.strip()


@dc.dataclass
class _Line:
    id: int
    market_name: str
    line_name: str
    odds: int
    market_id: int
    event_id: int
    value: any = None


@dc.dataclass
class _Game:
    id: int
    away_team: str
    home_team: str
    event_name: str
    game_name: str  # like CS or LOL
    start_time: str
    status: str
    tournament_name: str = None
    lines: List[_Line] = None

    def __post_init__(self):
        if self.lines is None:
            self.lines = []

    def add_line(self, new_line: _Line):
        self.lines.append(new_line)

    def lines_to_betting_data(self) -> List[BettingData]:
        """"""
        output = []
        for line in self.lines:
            output.append(
                BettingData(
                    sport=leagues.Sport.ESPORTS,
                    league=self.game_name,
                    event=self.event_name,
                    market=line.market_name,
                    line=line.line_name,
                    value=line.value,
                    odds=line.odds,
                    start_time=self.start_time,
                    group_id=0,
                    event_id=self.id,
                    line_id=line.id,
                    link="https://www.betonline.ag/esports",
                )
            )

        return output

    @classmethod
    def from_dict(cls, input_dict: dict) -> "_Game":
        """Create from input dict."""
        away_team = utils.clean_esports_name(input_dict["AwayTeamName"])
        home_team = utils.clean_esports_name(input_dict["HomeTeamName"])
        return cls(
            id=input_dict["ID"],
            away_team=away_team,
            home_team=home_team,
            event_name=f"{home_team} vs {away_team}",
            game_name=input_dict["Category"].get("Name", "None"),
            start_time=input_dict["DateOfMatch"],
            status=input_dict["Status"],
            tournament_name=input_dict.get("Tournament", {}).get("Name", "None"),
        )


def parse_esports_lines(game_markets: dict) -> List[_Line]:
    game_id = game_markets["ID"]
    markets_map = {x["ID"]: x for x in game_markets["ActiveMarkets"]}
    lines = []
    for line in game_markets["ActiveOdds"]:
        if line.get("Value", 0) > 1.01:
            _market = markets_map[line["MarketID"]]
            lines.append(
                _Line(
                    id=line["ID"],
                    market_name=_market["Name"],
                    line_name=utils.clean_esports_name(line["Title"]),
                    odds=odds.decimal_to_american(line["Value"]),
                    market_id=_market["ID"],
                    event_id=game_id,
                    value=line.get("TitleSuffix"),
                )
            )
    return lines


def _fetch_esports_events() -> dict:
    resp_events = requests.get(EVENTS_URL, headers=HEADERS, proxies=get_smart_proxy_dict())
    return resp_events.json()


def _fetch_esports_lines(tournament_ids: List[str]) -> List[dict]:
    resp_list = _async_fetch_esports_lines(tournament_ids)
    output = []
    for resp, t_id in zip(resp_list, tournament_ids):
        if not resp.ok:
            print(f"[BetOnline] Esports failed on tournament id: {t_id}")
            continue
        output.extend(resp.json())

    return output


def _async_fetch_esports_lines(tournament_ids: List[str]) -> List[requests.Response]:
    MAX_CONNECTIONS = 5
    temp_list = [TOURNAMENT_URL.format(t_id) for t_id in tournament_ids]
    results = []
    while temp_list:
        time.sleep(0.3)
        sublist = temp_list[:MAX_CONNECTIONS]
        del temp_list[:MAX_CONNECTIONS]
        rs = (grequests.get(u, headers=HEADERS, timeout=1, proxies=get_smart_proxy_dict()) for u in sublist)
        results.extend(grequests.map(rs))
    return results


def get_esports_lines() -> List[BettingData]:
    events_raw = _fetch_esports_events()
    tournament_ids = list(set([x["Tournament"]["ID"] for x in events_raw]))
    lines_raw = _fetch_esports_lines(tournament_ids)
    lines = []
    for line_raw in lines_raw:
        lines.extend(parse_esports_lines(line_raw))

    events: Dict[int, _Game] = {event["ID"]: _Game.from_dict(event) for event in events_raw}
    for line in lines:
        if line.event_id in events:
            events[line.event_id].add_line(line)

    betting_data = []
    for _, event in events.items():
        betting_data.extend(event.lines_to_betting_data())

    return betting_data


def _parse_menu_leagues(data: dict, sport: leagues.Sport) -> List[_MenuLeague]:
    output = []
    for row in data["SubMenuItems"]:
        for league_row in row["SubMenuItems"]:
            url_split = league_row["URL"].split("/")
            if len(url_split) == 3:
                # League
                if not _is_bad_league(row["Name"] + league_row["Name"]):
                    output.append(
                        _MenuLeague(
                            sport=sport,
                            league=row["Name"].strip(),
                            sport_str=url_split[1],
                            league_str=url_split[2],
                            url=_BASE_URL+league_row["URL"],
                            is_contest=league_row.get("IsContest", False),
                            has_games=league_row.get("HasGames", False),
                            num_events=league_row.get("NumEvents", 0),
                        )
                    )
            elif len(url_split) == 4:
                # Schedule Text
                if not _is_bad_league(row["Name"] + league_row["Name"]):
                    output.append(
                        _MenuLeague(
                            sport=sport,
                            league=f'{row["Name"].strip()} - {league_row["Name"].strip()}',
                            sport_str=url_split[1],
                            league_str=url_split[2],
                            schedule_text=url_split[3],
                            url=_BASE_URL+league_row["URL"],
                            is_contest=league_row.get("IsContest", False),
                            has_games=league_row.get("HasGames", False),
                            num_events=league_row.get("NumEvents", 0),
                        )
                    )
            else:
                raise ValueError(
                    f"[BetOnline] error in url split. expected len 3 or 4, got {len(url_split)} - {league_row['URL']}"
                )
    return output


@functools.lru_cache
def get_menu() -> List[dict]:
    time.sleep(0.05)
    resp = requests.post(MENU_URL, json=0, headers=HEADERS, proxies=get_smart_proxy_dict())

    if not resp.ok:
        # TODO handle errors
        print(f"Response Not okay: {resp.reason}")
        pass

    data = resp.json()
    all_menus = []
    for menu_items in data["MenuItems"]:
        all_menus.extend(menu_items["SubMenuItems"])

    # for sport_data in all_menus:
    #     print(f"\n{sport_data['Name']}")
    #     for row in sport_data["SubMenuItems"]:
    #         for league_row in row["SubMenuItems"]:
    #             print(
    #                 f"{row['Name'].strip()}\t"
    #                 f"{league_row.get('NumEvents', 0)}"
    #             )

    return all_menus


def get_leagues_from_menu(sport: leagues.Sport) -> List[_MenuLeague]:
    all_menus = get_menu()
    sport_name = "Martial Arts" if sport == leagues.Sport.MMA else sport.capitalize()
    sport_data = [x for x in all_menus if x["Name"].lower() == sport_name.lower()][0]
    return _parse_menu_leagues(sport_data, sport)


def _fetch_league_api(league: _MenuLeague):
    return requests.post(
        league.post_url,
        json=league.payload,
        headers=HEADERS,
        proxies=get_smart_proxy_dict(),
        timeout=2,
    )


def _fetch_league_data(driver, league: _MenuLeague) -> dict:
    jsrequest = build_js_request(league.post_url, HEADERS, league.payload)
    result = driver.execute_script(jsrequest)
    if result == "":
        print(f"[BetOnline] Empty response for league {league.league}")
        return {}
    return json.loads(result)


class BetOnline(SiteBaseClass):
    def __init__(self):
        super().__init__(SITE_NAME)

    def fetch_data(self, sport: leagues.Sport) -> List[BettingData]:
        if sport == leagues.Sport.ESPORTS:
            self.data = get_esports_lines()
            return self.data

        league_list = get_leagues_from_menu(sport)
        league_list = [lg for lg in league_list if lg.num_events > 0 and lg.has_games]
        data = []

        driver = get_browser(proxy=True)
        if 'betonline' not in driver.current_url:
            driver.get("https://sports.betonline.ag/sportsbook")

        for league in tqdm(
            league_list, desc=f"[BetOnline] searching {len(league_list):2.0f} leagues", bar_format=TQDM_BAR_FORMAT
        ):
            data.extend(self._fetch_league_data(driver, league))

        self.data = data
        return data

    def _fetch_league_data(self, driver, league: _MenuLeague) -> List[BettingData]:
        if not league.schedule_text:
            resp = _fetch_league_api(league)
            if resp is not None and resp.ok:
                parsed_data = _parse_json_data(resp.json(), league)
            else:
                print(f"[BetOnline] Broke on {league.league}")
                data_dict = _fetch_league_data(driver, league)
                parsed_data = _parse_json_data(data_dict, league)
        else:
            try:
                data_dict = _fetch_league_data(driver, league)
                parsed_data = _parse_json_data(data_dict, league)
            except:
                print(f"[BetOnline] Broke on {league.league}")
                print(f"[BetOnline] Retrying once...")
                driver.quit()

                driver = get_new_browser(proxy=False)
                driver.fullscreen_window()
                driver.get("https://sports.betonline.ag/sportsbook")
                try:
                    data_dict = _fetch_league_data(driver, league)
                    parsed_data = _parse_json_data(data_dict, league)
                except:
                    print(f"[BetOnline] Broke on {league.league} twice")
                    parsed_data = []

        data = [BettingData.from_dict(res) for res in parsed_data]
        self.data = data
        return self.data


"""
# Betting data
URL = "https://api-betslip.betonline.ag/betslip/place-bets"
PAYLOAD = {
  "state": {
    "lines": [
      {
        "eventId": 490301156,  # event["GameId"]
        "marketId": 1,  # always 1?
        "selectionId": 728,  # event["HomeRotation"] or event["AwayRotation"]
        "periodId": 0,  # 0 for game
        "wagerType": 2,  # 1 for spread, 2 for MoneyLine, 3 for Over/Under
        "overUnder": 0,  # 0/1 for Over/Under
        "marketType": 0,  # always 0?
        "source": 3  # always 3
      }
    ],
    "straight": {
      "picks": [
        {
          "lineIndex": 0,
          "odds": 135,  # odds
          "points": 0,  # Value for non-moneyline
          "initialOdds": 135,  # odds
          "initialPoints": 0, # Value for non-moneyline
          "toRisk": 250,  # Amount
          "pitcherOption": -1,
          "useFreePlay": false
        }
      ]
    },
    "parlay": {
      "picks": [],
      "toRisk": 0
    },
    "robin": {
      "picks": [],
      "robinOptions": []
    },
    "teaser": {
      "picks": []
    },
    "ifbet": {
      "picks": [],
      "ifBetOptionSelected": 0
    },
    "reverse": {
      "picks": []
    }
  },
  "isConfirmedBet": true,
  "lineChangeOption": 1,
  "device": 3
}
HEADERS = {
    "authorization": "Bearer ",
    "dnt": "1",
    "gsetting": "bolnasite",
})
"""


