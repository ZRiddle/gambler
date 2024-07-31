

import json
import os
import re
import time
from typing import Union
from rich import print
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
driver = browsers.get_browser(headless=False)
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







from src.db import *
from src.ml.processors import *


def get_data() -> pd.DataFrame:
    """Get data."""
    with get_session() as session:
        bets = (
            session.query(Bet)
            .join(PodAlert, PodAlert.id == Bet.alert_id)
            .join(Line, Line.id == Bet.line_id)
            .filter(
                Bet.event_id,
                Bet.is_winner.is_not(None),
                Bet.to_win > 0,
                Bet.odds <= 350,
                Bet.alert_id.is_not(None),
                Bet.alert_id > 0,
                PodAlert.bet_limit >= 1000,
                Line.id.is_not(None),
                Bet.created_at < dt.datetime.utcnow() - dt.timedelta(days=3)
            )
            .all()
        )
        data = []
        for bet in bets:
            data.append({
                "event_id": bet.event_id,
                "outcome_id": bet.line.outcome_id,
                "sport": bet.event.sport.name,
                "league": bet.event.league,
                "time_to_game": bet.alert.time_to_game_seconds/60/60,
                # "perc_change": bet.alert.perc_change,
                "period": bet.line.period,
                "market": bet.line.market,
                "bet_odds": bet.line.last_odds,
                "no_vig_price": bet.alert.no_vig_price,
                "book_id": bet.book_id,
                "bet_limit": bet.alert.bet_limit,
                "bet_amount": bet.bet_amount,
                "win_amount": bet.win_amount,
                "line_max_bet": bet.line.max_bet,
            })
    return pd.DataFrame(data)




def simulate_mult(df, mult: float, max_bet: float):
    df["bet_amount_sim"] = df["bet_amount"] * mult
    # Cap bet_amount based on line_max_bet
    df["bet_amount_sim"] = df[["bet_amount_sim", "line_max_bet"]].min(axis=1)
    # Cap bet amount based on max_bet
    df.loc[df["bet_amount_sim"] > max_bet, "bet_amount_sim"] = max_bet
    # Win amount is adjusted based on the new bet amount
    df["win_amount_sim"] = df["bet_amount_sim"] * (df["win_amount"] / df["bet_amount"])
    return df


def eval_df(
    df,
    mult_list: list = None,
    max_bet_list: list = None,
) -> pd.DataFrame:
    if not mult_list:
        mult_list = [1.0, 2.0, 3.0, 5.0, 10, 100, 1000, 10000]
    if not max_bet_list:
        max_bet_list = [2000, 3000, 4500, 5000, 5500, 6000, 7000, 10000]
    df_temp = df[df.league == league].copy()
    #
    base_profit = df_temp["win_amount"].sum() - df_temp["bet_amount"].sum()
    base_bet_amount = df_temp["bet_amount"].sum()
    #
    print("Max\tMult\tProfit\tBet\tProfit\tBet Amt\tProfit %")
    print("-"*55)
    output = []
    for max_bet in max_bet_list:
        for mult in mult_list:
            df_temp = simulate_mult(df_temp, mult, max_bet)
            profit = df_temp["win_amount_sim"].sum() - df_temp["bet_amount_sim"].sum()
            bet_amount = df_temp["bet_amount_sim"].sum()
            print(
                f"{max_bet}\t"
                f"{mult}\t"
                f"{profit/1000:.1f}k\t"
                f"{bet_amount/1000:.0f}k\t"
                f"{(profit-base_profit)/1000:.1f}k\t"
                f"{(bet_amount-base_bet_amount)/1000:.1f}k\t"
                f"{(profit-base_profit)/base_profit:.1%}\t"
            )
            output.append([
                max_bet, mult, profit, bet_amount, profit-base_profit,
                bet_amount-base_bet_amount, (profit-base_profit)/base_profit
            ])
    return pd.DataFrame(output, columns=[
        "max_bet",
        "mult",
        "profit",
        "bet_amount",
        "profit_diff",
        "bet_amount_diff",
        "profit_perc",
    ])

df = get_data()


df = df.loc[df.book_id.isin([3, 7])]
df = df[df.line_max_bet > 0]
print(df.shape)


df["bet_amount_sim"] = df["bet_amount"]
df["win_amount_sim"] = df["win_amount"]


# Top leagues
df["profit"] = df["win_amount"] - df["bet_amount"]
grp = df.groupby("league")["profit"].sum().sort_values(ascending=False)
print(grp.head(10))


league_sims = []
for league in ["MLB", "WNBA"]:
    print(f"\n{league}")
    df_t = eval_df(
        df.loc[df.league == "MLB"],
        # mult_list=[1.0, 2.7],
        # max_bet_list=[2500, 3000, 3500],
    )
    league_sims.append(df_t)

df_mlb = league_sims[0]
df_mlb.sort_values("profit_diff", ascending=False).head(10)



# Try to backfill bet limits

df = df.loc[df.book_id.isin([3, 7])]
df_mlb = df[df.league == "MLB"]
df_mlb = df_mlb[~df_mlb.market.str.contains('Total -')]
grp = df_mlb.groupby(["book_id", "period", "market", "bet_limit"])[["book_id"]].count()
grp.tail(50)


