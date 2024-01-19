
import datetime as dt
from typing import List, Union

import bs4
from bs4 import BeautifulSoup
import requests

from src import leagues
from src.betting_data import BettingData
from src.websites.core import SiteBaseClass

SITE_NAME = "BetUs"

URL = "https://www.betus.com.pa/sportsbook/{}/"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/75.0.3770.142 Safari/537.36",
    "Dnt": "1",
}

_LEAGUE_URL = {
    leagues.AUSTRALIAN_OPEN: "atp",
    leagues.COLLEGE_BASKETBALL: "college-basketball",
    leagues.NFL: "nfl",
    leagues.NHL: "nhl",
    leagues.MMA: "ufc",
}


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
        # print(f"Bad Spread: '{txt}'")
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


def _get_event(game_data, league: Union[str, leagues.Sport]):
    if leagues.get_sport(league) in [leagues.Sport.MMA, leagues.Sport.TENNIS]:
        return f"{game_data[0]['Team']} vs {game_data[1]['Team']}"
    return f"{game_data[0]['Team']} @ {game_data[1]['Team']}"


def _parse_data(soup: bs4.BeautifulSoup, league: str) -> List[dict]:
    output = []
    blocks = soup.find_all(id="game-lines")
    for block in blocks:
        game_date = block.find(class_="date font-weight-normal").text.split("\xa0")[0]
        games = block.find_all(class_="normal")
        for game in games:
            bet_text = [r.text.strip() for r in game.find_all(class_="g-ln")]
            game_lines = parse_lines(bet_text)
            parsed_data = _parse_market_line_odds(game_lines)
            for row in parsed_data:
                if row[3] in ["", "0", 0, None]:
                    # This means it isn't a valid bet
                    continue
                new_line = {
                    "league": league,
                    "event": _get_event(game_lines, league),
                    "market": row[0],
                    "line": row[1],
                    "value": row[2],
                    "odds": row[3],
                    "last_modified": None,
                    "start_time": dt.datetime.strptime(game_date, '%a, %b %d, %Y').strftime("%Y-%m-%d"),

                    "group_id": 0,
                    "event_id": 0,
                    "line_id": 0,
                }
                output.append(new_line)
    return output


class BetUS(SiteBaseClass):
    def __init__(self):
        super().__init__(SITE_NAME)

    def fetch_data(self, league: Union[str, leagues.Sport]) -> List[BettingData]:
        if league not in _LEAGUE_URL:
            print(f"BetUS not setup for league: {league}")
            return []
        url = URL.format(_LEAGUE_URL[league])
        resp = requests.get(url, headers=HEADERS)

        if not resp.ok:
            # TODO handle errors
            print(f"Response Not okay: {resp.reason}")
            pass

        soup = BeautifulSoup(
            resp.text.replace('class="col-3 p-0', 'class="g-ln col-3 p-0'),
            "html.parser",
        )
        parsed_data = _parse_data(soup, league)
        data = [BettingData.from_dict(res) for res in parsed_data]
        self.data = data
        return data

