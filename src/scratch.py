
# data[0]["result"]["data"]["json"]["document"]["value"]
# 'event_id': 1589069443, 'sport_id': 1, 'league_id': 2641, 'league_name': 'UEFA - EURO Women Qualifiers', 'starts': 1712682000000, 'last': 1712680986, 'home': 'Sweden', 'away': 'France', 'event_type': 'prematch', 'parent_id': None, 'resulting_unit': 'Regular', 'is_have_odds': True, 'periods': {}
# periods = {"num_0": {
#    'money_line': {},
#    'spreads': {},
#    'totals': {},
#    'team_total': {},
#    }}
import json
import os
import re
import time
from typing import Union

import grequests
import click
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as ec
from selenium.webdriver.common.by import By

from src.bet import browsers, auth, logger
from src.bet.utils import red, green, bold


_MONEYLINE_MATCHES = ["Money Line", "MoneyLine", "Money Line Game"]
_SPREAD_MATCHES = ["Game Hcp", "Puck Line Game", "Point Spread Game", "Handicap Game", "Handicap"]
_TOTAL_MATCHES = ["Total", "Total Game"]


_MARKET_TITLE_MATCHES = {
    "MoneyLine": ["Money Line Game", "Money Line Fight Lines"],
    "Point Spread": ["Puck Line Game", "Point Spread Game", "Game Hcp Game", "Handicap Game"],
    "Total": ["Total Game", "Total Fight Lines"],
}

_BETUS_USERNAME = "BETUS_USERNAME"
_BETUS_PASSWORD = "BETUS_PASSWORD"

line_name = "New Jersey Devils"
line_odds = "+110"
game_url = "https://www.betus.com.pa/sportsbook/nhl/devils-vs-islanders/"

line_name = line_name.title()
line_odds = str(line_odds)
market_name = "MoneyLine"

authb = auth.AuthBackend(
    site="betus",
    username=os.environ[_BETUS_USERNAME],
    password=os.environ[_BETUS_PASSWORD],
)
logger.debug("Setting up browser...")
driver = browsers.get_browser(headless=False, proxy=False)
logger.debug("Logging in...")
driver = authb.authenticate_agent(driver)

if driver.current_url != game_url:
    driver.get(game_url)

logger.debug(f"Waiting for page to load...")
markets_selector = ec.presence_of_element_located((By.CLASS_NAME, "main-markets-container"))
WebDriverWait(driver, 5).until(markets_selector)

logger.debug(f"Searching for bet...")
boxes = driver.find_elements(
    By.CLASS_NAME,
    "main-markets-container",
)

boxes = driver.find_elements(
    By.CLASS_NAME,
    "main-markets-container",
)

for box in boxes:
    title = box.find_element(By.CLASS_NAME, "main-markets-title").text.strip()
    print(title)

market_box = find_market_box(boxes, market_name)
bet_box = get_bet_box(market_box, market_name, line_name)
_validate_bet_box_odds(bet_box, line_odds)
_validate_bet_box_value(bet_box, line_value)
bet_box.click()










from src.book.betnow.scrape import *
import dataclasses as dc
import datetime as dt
from typing import List
from src import leagues


@dc.dataclass
class EventData:
    name: str
    sport: leagues.Sport
    league: str
    start_time: dt.datetime
    teams: List[str]
    lines: List[dict] = None



# Setup
soup_all = fetch_all_events_soup()
league_names = [x.text.strip() for x in soup_all.find_all(class_="sbl_league")]
league_soups = soup_all.find_all(class_="leagueswrapper")
league_sport_map = {lg.league: lg.sport for lg in fetch_leagues_from_menu()}

idx = -26
league_name = league_names[idx]
soup = league_soups[idx]
sport = league_sport_map[league_name]

output = []
teams = []
line_list = []
current_date = None
eles = [x for x in soup.select('.leagueswrapper > table, .leagueswrapper > table + table')]
for element in eles[:10]:
    is_bad_game = False
    # Check for a date and update the current_date variable
    if 'title' in element.get('class', []):
        date_cell = element.find('td', align='left')
        if date_cell:
            current_date = date_cell.get_text(strip=True)
    # Process game information
    elif 'gamelinesborder' in element.get('class', []):
        # Iterate over game rows within the table
        for game_row in element.select('tr'):
            if game_row.find('span', class_='rowGameLineOnHold0'):
                # Game is not available for betting
                is_bad_game = True
            # Extract the time for the game
            time_cell = game_row.find('span', class_='NoOnHold')
            if time_cell:
                # Iterate over game rows within the table
                # Reset the teams and lines for each group
                if teams:
                    output.append(EventData(
                        name=f"{teams[0]} vs {teams[1]}",
                        sport=sport,
                        league=league_name,
                        start_time=game_datetime,
                        teams=teams,
                        lines=line_list,
                    ))
                is_bad_game = False
                teams = []
                line_list = []
                game_time = time_cell.get_text(strip=True)
                game_datetime = dt.datetime.strptime(f"{current_date} {game_time}", '%a, %d %b %Y %I:%M %p')
            if is_bad_game:
                continue
            # print(game_row)
            team_cell = game_row.find('td', class_='gameInfoDisplay')
            if not team_cell:
                continue
            team_info = team_cell.get_text(strip=True).split("\r\n")[1].strip()
            if team_info[-5:] == " Draw":
                team_info = "Draw"
            teams.append(team_info)
            # Parse spread line
            spread_cell = game_row.find('td', align='left', width="80")
            if spread_cell:
                spread_info = parse_line_info(spread_cell, "Spread", team_info)
                bet_id = spread_cell.find_previous_sibling('td').find('input')['value']
                spread_info.update({"bet_id": bet_id})
                line_list.append(spread_info)
            # Parse total line
            total_cells = game_row.find_all('td', width="80")  # The second cell with width="80"
            if total_cells and len(total_cells) > 1:
                total_cell = total_cells[1]
                total_info = parse_line_info(total_cell, "Total", team_info)  # team_info is used as a placeholder
                bet_id = total_cell.find_previous_sibling('td').find('input')['value']
                total_info.update({"bet_id": bet_id})
                line_list.append(total_info)
            # Parse money line
            money_line_cell = game_row.find('td', align='left', style="", width="50")
            if money_line_cell:
                money_line_info = parse_line_info(money_line_cell, "MoneyLine", team_info)
                bet_id = money_line_cell.find_previous_sibling('td').find('input')['value']
                money_line_info.update({"bet_id": bet_id})
                line_list.append(money_line_info)

if teams:
    output.append(EventData(
        name=f"{teams[0]} vs {teams[1]}",
        sport=sport,
        league=league_name,
        start_time=game_datetime,
        teams=teams,
        lines=line_list,
    ))

for row in output:
    print(row)