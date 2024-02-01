import dataclasses as dc
import datetime as dt
import functools
import time
from typing import List, Union, Optional, Dict

import bs4
import grequests
from bs4 import BeautifulSoup
import requests
import tqdm

from src.proxy import get_smart_proxy_dict
from src.const import TQDM_BAR_FORMAT
from src import leagues
from src import odds
from src.betting_data import BettingData
from src.websites.core import SiteBaseClass
from src.websites import utils

SITE_NAME = "BetUs"

BASE_URL = "https://www.betus.com.pa{}"
URL = "https://www.betus.com.pa/sportsbook/{}/"
ESPORTS_EVENTS_URL = "http://uplay.betus.com.pa/api/bettingfeed/prematch/events?LangCode=en-US"
ESPORTS_API = "http://uplay.betus.com.pa/api/bettingfeed/preview/markets/bysport?LangCode=en-US&SportSystemId=66"


HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Dnt": "1",
}

_LEAGUE_URL = {
    leagues.AUSTRALIAN_OPEN: "atp",
    leagues.COLLEGE_BASKETBALL: "college-basketball",
    leagues.NFL: "nfl",
    leagues.NHL: "nhl",
    leagues.MMA: "ufc",
}


_SPORT_NAME_LOOKUP = {
    leagues.Sport.ESPORTS: 'eSports',
    leagues.Sport.HOCKEY: 'Ice Hockey',
    leagues.Sport.MMA: 'Martial Arts',
    leagues.Sport.RUGBY_UNION: 'Rugby Union',
    leagues.Sport.TABLE_TENNIS: 'Table Tennis',
}

_BAD_LEAGUE_MATCHES = [
    "props", "divisions", "conferences", "specials", "outrights",
]


def _is_bad_league(league_name: str) -> bool:
    for match in _BAD_LEAGUE_MATCHES:
        if match.lower() in league_name.lower():
            return True
    return False


def _fetch_esports_events() -> dict:
    resp_events = requests.get(ESPORTS_EVENTS_URL, headers=HEADERS, proxies=get_smart_proxy_dict())
    return resp_events.json()


def _fetch_esports_lines() -> dict:
    resp = requests.get(ESPORTS_API, headers=HEADERS, proxies=get_smart_proxy_dict())
    return resp.json()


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
                    link=BASE_URL.format("/e-sports/"),
                )
            )

        return output

    @classmethod
    def from_dict(cls, input_dict: dict) -> "_Game":
        """Create from input dict.

        input:
        {'ActiveMarkets': [],
         'ActiveOdds': [],
         'AwayTeamName': 'White Dragons',
         'BettingAvailability': 1,
         'BettingSourceType': 1,
         'Category': {'ID': 3578,
                      'LocalizedLabel': None,
                      'Name': 'League of Legends',
                      'OriginalName': 'League of Legends',
                      'Rank': 105,
                      'SportTypeID': 2357},
         'DateOfMatch': '2024-01-25T19:00:00',
         'HomeTeamName': 'EGN Esports',
         'ID': 3279360,
         'IsLive': False,
         'MarketsCount': 0,
         'Name': 'EGN Esports - White Dragons',
         'OutcomesCount': 0,
         'SportTypeID': 2357,
         'Status': 'Not started',
         'Tournament': {'FullName': None,
                        'ID': 50290,
                        'LocalizedLabel': None,
                        'Name': 'LPLOL',
                        'Rank': 137,
                        'SportCategoryID': 3578},
         'Type': 1}
        """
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


def get_esports_lines() -> List[BettingData]:
    events_raw = _fetch_esports_events()
    lines_raw = _fetch_esports_lines()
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


def parse_lines(bet_text: List[str]):
    """Parse bet lines.

    Order is Point Spread, MoneyLine, Total for each team
    Input: [
        '301', 'Houston Texans', '+9½ -110', '+338', 'O\xa043½\xa0\n-110', 'O\xa017½\xa0\n-135\n\nU\xa017½\xa0\n+105',
        '302', 'Baltimore Ravens', '-440', 'U\xa043½\xa0\n-110', 'O\xa027½\xa0\n-110\n\nU\xa027½\xa0\n-120',
    ]
    """
    return [
        {
            "Id": bet_text[0],
            "Team": bet_text[1],
            "Point Spread": _parse_point_spread(bet_text[2], bet_text[1]),
            "MoneyLine": {
                "line": bet_text[1],
                "odds": bet_text[3],
                "value": None,
            },
            "Total": _parse_total(bet_text[4])
        },
        {
            "Id": bet_text[6],
            "Team": bet_text[7],
            "Point Spread": _parse_point_spread(bet_text[8], bet_text[7]),
            "MoneyLine": {
                "line": bet_text[7],
                "odds": bet_text[9],
                "value": None,
            },
            "Total": _parse_total(bet_text[10])
        },
    ]


def _parse_point_spread(txt: str, team: str) -> dict:
    """Parse point spread.

    Input: '-9½ -110'
    Output: {
        "line": team,
        "value": -9.5,
        "odds": -110,
    }
    """
    parsed_txt = txt.replace("½", ".5").strip().split(" ")
    if len(parsed_txt) != 2:
        return {
            "line": "",
            "odds": "",
            "value": "",
        }
    value, odds_ = parsed_txt
    return {
        "line": team.strip(),
        "odds": odds_.strip(),
        "value": value.strip(),
    }


def _parse_total(txt: str) -> dict:
    """Parse Total Over/Under.

    Input: 'O\xa043½\xa0\n-110'
    Output: {
        "line": Over,
        "value": 43.5,
        "odds": -110,
    }
    """
    parsed_txt = txt.strip().replace("½", ".5").split("\xa0")
    if len(parsed_txt) != 3:
        # print(f"Bad Total: '{txt}'")
        return {
            "line": "",
            "odds": "",
            "value": "",
        }
    line, value, odds_ = parsed_txt
    if line == "O":
        line_txt = "Over"
    elif line == "U":
        line_txt = "Under"
    else:
        raise ValueError(f"Line not in [O, U], got {line} from {txt}")
    return {
        "line": line_txt.strip(),
        "odds": odds_.strip(),
        "value": value.strip(),
    }


def _parse_market_line_odds(game_data: List[dict]) -> List[tuple]:
    output = []
    for row in game_data:
        for bet_type in ["Point Spread", "MoneyLine", "Total"]:
            output.append(
                (
                    bet_type,
                    row[bet_type]["line"],
                    row[bet_type]["value"],
                    row[bet_type]["odds"],
                ),
            )
    return output


def _get_last_name_only(name: str) -> str:
    """Get last name only for sports like tennis and MMA."""
    if "," in name:
        last, first = name.split(",")
        return f"{last.strip()}"
    # Otherwise assume its first then last
    return name.strip().split(" ")[-1].strip()


def _clean_name(name: str, sport: leagues.Sport) -> str:
    if "/" in name:
        # Clean doubles names. Only get last names.
        p1, p2 = name.strip().split("/")
        p1 = p1.strip().split(" ")[-1]
        p2 = p2.strip().split(" ")[-1]
        return f"{p1} & {p2}"
    elif sport in [leagues.Sport.BOXING, leagues.Sport.MMA, leagues.Sport.TENNIS, leagues.Sport.TABLE_TENNIS]:
        return _get_last_name_only(name)
    return name


def _get_event(game_data, league: Union[str, leagues.Sport], sport: Optional[leagues.Sport] = None):
    team0 = _clean_name(game_data[0]['Team'], sport)
    team1 = _clean_name(game_data[1]['Team'], sport)
    if (
            leagues.get_sport(league) in [
                leagues.Sport.BOXING, leagues.Sport.MMA, leagues.Sport.TENNIS, leagues.Sport.TABLE_TENNIS
            ] or
            sport in [leagues.Sport.BOXING, leagues.Sport.TENNIS, leagues.Sport.TABLE_TENNIS, leagues.Sport.ESPORTS]
    ):
        return f"{team0} vs {team1}"
    return f"{team0} @ {team1}"


def _parse_data(soup: bs4.BeautifulSoup, league: str, sport: Optional[leagues.Sport] = None) -> List[dict]:
    output = []
    blocks = soup.find_all(id="game-block")
    if not blocks:
        blocks = soup.find_all(class_="game-block")
    for block in blocks:
        game_date = block.find(class_="date font-weight-normal").text
        try:
            game_date = game_date.split("\xa0")[0]
        except:
            print(f"broke on game date: {game_date}")
            continue
        games = block.find_all(class_="normal")
        for game in games:
            game_time = game.find(class_="time").text.strip()
            game_link = game.find(class_="link-markets")["href"]
            bet_text = [r.text.strip() for r in game.find_all(class_="g-ln")]
            game_lines = parse_lines(bet_text)
            parsed_data = _parse_market_line_odds(game_lines)
            event_name = _get_event(game_lines, league, sport)
            for row in parsed_data:
                if row[3] in ["", "0", 0, None]:
                    # This means it isn't a valid bet
                    continue
                new_line = {
                    "sport": sport,
                    "league": league,
                    "event": event_name,
                    "market": row[0],
                    "line": _clean_name(row[1], sport),
                    "value": row[2],
                    "odds": row[3],
                    "last_modified": None,
                    "start_time": (
                        dt.datetime.strptime(game_date, '%a, %b %d, %Y').strftime("%Y-%m-%d")
                        + dt.datetime.strptime(game_time, "%I:%M%p").strftime("T%H:%M:%S")
                    ),

                    "group_id": 0,
                    "event_id": 0,
                    "line_id": 0,
                    "link": BASE_URL.format(game_link),
                }
                output.append(new_line)
    return output


def _async_fetch_urls(url_list: List[str]) -> List[requests.Response]:
    MAX_CONNECTIONS = 5
    results = []
    while url_list:
        time.sleep(0.3)
        sublist = url_list[:MAX_CONNECTIONS]
        del url_list[:MAX_CONNECTIONS]
        # , proxies=get_smart_proxy_dict()
        rs = (grequests.get(u, headers=HEADERS, timeout=8) for u in sublist)
        results.extend(grequests.map(rs))
    return results


@functools.lru_cache
def fetch_leagues(sport: leagues.Sport) -> List[dict]:
    """Fetch all the leagues for a given sport."""
    output = []
    resp = requests.get(URL.format("nhl"), headers=HEADERS, proxies=get_smart_proxy_dict())

    if not resp.ok:
        # TODO handle errors
        print(f"\n[BetUS] Response Not okay: {resp.reason}")
        pass

    soup = BeautifulSoup(
        resp.text.replace('class="col-3 p-0', 'class="g-ln col-3 p-0'),
        "html.parser",
    )
    sport_name = _SPORT_NAME_LOOKUP.get(sport, sport.capitalize()).replace(" ", "-")
    sport_list = soup.find(class_=sport_name)
    if sport_list is None:
        print(f"[BetUS] Failed to find list for Sport={sport}, sport_name={sport_name}")
        return output
    league_list = sport_list.find_all('li')
    for lg in league_list:
        league_name = lg.a.text.strip()
        league_href = lg.a['href']
        if _is_bad_league(league_name):
            continue
        output.append({"name": league_name, "href": league_href})

    return output


class BetUS(SiteBaseClass):
    def __init__(self):
        super().__init__(SITE_NAME)

    def fetch_data(self, league: Union[str, leagues.Sport]) -> List[BettingData]:
        if league == leagues.Sport.ESPORTS:
            self.data = get_esports_lines()
            return self.data
        output = []
        # Fetch all leagues for sport and scrape those pages.
        league_list = fetch_leagues(league)
        url_list = [BASE_URL.format(lg["href"]) for lg in league_list if not _is_bad_league(lg["name"])]
        resp_list = _async_fetch_urls(url_list)
        success_count = sum([(resp is not None and resp.ok) for resp in resp_list])
        print(f"[BetUS]     Success: {success_count}/{len(resp_list)}")
        loop = [(lg, resp) for lg, resp in zip(league_list, resp_list)]
        for lg, resp in tqdm.tqdm(
            loop, desc=f"[BetUS]     searching {len(league_list):2.0f} leagues", bar_format=TQDM_BAR_FORMAT,
        ):
            output.extend(self.fetch_league_data(lg["name"], resp, league))

        self.data = output
        return output

    def fetch_league_data(
        self,
        league: Union[str, leagues.Sport],
        resp: requests.Response,
        sport: Optional[leagues.Sport] = None,
    ) -> List[BettingData]:
        if resp is None or not resp.ok:
            reason = resp.reason if resp else resp
            print(f"[BetUS] Response not okay for league: {league}, {reason}")
            return []
        soup = BeautifulSoup(
            resp.text.replace('class="col-3 p-0', 'class="g-ln col-3 p-0'),
            "html.parser",
        )
        parsed_data = _parse_data(soup, league, sport)
        data = [BettingData.from_dict(res) for res in parsed_data]
        self.data = data
        return data
