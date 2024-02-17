"""BetOnline placing bets."""
import os
import time
from typing import Union, List

import grequests

import click
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as ec
from selenium.webdriver.common.by import By

from src.bet import browsers, auth, logger
from src.bet.utils import red, green, bold


_USERNAME = "BETONLINE_USERNAME"
_PASSWORD = "BETONLINE_PASSWORD"

_MARKET_NAMES_MAP = {
    "Spread": "Point Spread",
    "Puck Line": "Point Spread",
    "Money Line": "MoneyLine",
}


# Testing Params
game_url = "https://sports.betonline.eu/sportsbook/martial-arts/mma/game/490275879"
market_name = "MoneyLine"
line_name = "Blaydes"
line_odds = "-115"
line_value = ""
bet_amount = 5.0


def place_bet(
    game_url: str,
    market_name: str,
    line_name: str,
    line_odds: Union[str, int],
    line_value: str,
    bet_amount: float = 5.0,
    no_prompt: bool = False,
):
    """Place a bet on BetOnline.

    :param game_url: url for bets
    :param market_name: MoneyLine, Spread, Total
    :param line_name:
    :param line_odds:
    :param line_value:
    :param bet_amount:
    :param no_prompt: If True, auto-bet without a final prompt
    :return:
    """
    line_name = line_name.title()
    line_odds = str(line_odds)

    authb = auth.AuthBackend(
        site="betonline",
        username=os.environ[_USERNAME],
        password=os.environ[_PASSWORD],
    )
    logger.debug("Setting up browser...")
    driver = browsers.get_browser(headless=False, proxy=False)
    # Navigate to login page
    logger.debug("Logging in...")
    driver = authb.authenticate_agent(driver)

    if driver.current_url != game_url:
        driver.get(game_url)

    _find_and_click_bet(driver, market_name, line_name, line_odds, line_value)
    time.sleep(2)

    bet_amount = _validate_bet_amount(bet_amount)

    _set_bet_amount(driver, bet_amount)

    confirm_button = driver.find_element(By.CLASS_NAME, "confirm-button")
    if no_prompt or click.confirm(bold("Place Bet?")):
        confirm_button.click()
        logger.debug(green("Bet placed!"))
    else:
        logger.debug(red("Bet aborted."))
        driver.quit()
        return

    logger.debug("Waiting for confirmation text...")
    # Check if it worked
    confirm_element = ec.presence_of_element_located((By.ID, "confirmSlip"))
    WebDriverWait(driver, 5).until(confirm_element)

    confirm_element = driver.find_element(By.ID, "confirmSlip")
    resp_text = confirm_element.find_element(By.CLASS_NAME, "readback-wagers").text.strip()
    logger.debug(f"Response: {resp_text}")
    # TODO - figure out if text is good or bad.


def _find_and_click_bet(driver, market_name: str, line_name: str, line_odds: str, line_value: str):
    logger.debug(f"Waiting for page to load...")
    markets_selector = ec.presence_of_element_located((By.CLASS_NAME, "eventView-content"))
    WebDriverWait(driver, 15).until(markets_selector)

    logger.debug(f"Searching for bet...")
    boxes = driver.find_elements(By.CLASS_NAME, "panel-row")

    market_box = find_market_box(boxes, market_name)
    bet_box = get_bet_box(market_box, market_name, line_name)
    _validate_bet_box_odds(bet_box, line_odds)
    _validate_bet_box_value(bet_box, line_value)
    bet_box.click()
    logger.debug(green("Bet clicked!"))
    logger.debug("Waiting for bet slip pop-up...")

    bet_slip_selector = ec.presence_of_element_located((By.XPATH, "//div[@data-testid='bet-pick-container']"))
    WebDriverWait(driver, 20).until(bet_slip_selector)
    logger.debug(green("BetSlip found!"))


def find_market_box(boxes, market) -> WebElement:
    market_title_matches = ["Game Period", "Match Period"]
    for box in boxes:
        title = box.find_element(By.CLASS_NAME, "panel-title").text.strip()
        if title in market_title_matches:
            return box
    all_titles = [box.find_element(By.CLASS_NAME, "panel-title").text for box in boxes]
    raise RuntimeError(f"No box found matching market: {market}. Box titles: {all_titles}")


def get_bet_box(market_box, market: str, line_name: str):
    logger.debug("Searching for line...")
    # row[0] will be header
    rows = [row for row in market_box.find_elements(By.CLASS_NAME, "is-header")]
    market_names = [m.text.strip() for m in rows[0].find_elements(By.CLASS_NAME, "picksTable-cell")]
    row = _get_bet_row(rows, market, line_name)
    column_idx = _get_market_column_index(market, market_names)
    boxes = row.find_elements(By.CLASS_NAME, "picksTable-cell")
    return boxes[column_idx]


def _get_bet_row(rows: List[WebElement], market: str, line_name: str) -> WebElement:
    """row[0] will be header so don't return that one."""
    if market == "Total":
        if line_name == "Over":
            return rows[1]
        if line_name == "Under":
            return rows[2]
        raise ValueError(red(f"Bad line name: '{line_name}' for market={market}. Expected one of ['Over', 'Under']"))
    # Otherwise the line_name should be the team name
    for row in rows[1:]:
        team_name = row.find_element(By.CLASS_NAME, "is-label").text
        if line_name.lower() in team_name.lower():
            logger.debug(green(f"Found line '{line_name}' in '{team_name}'"))
            return row
    team_names = [row.find_element(By.CLASS_NAME, "is-label").text.lower() for row in rows[1:]]
    raise ValueError(red(f"Couldn't find line {line_name} in teams: {team_names}"))


def _get_market_column_index(market: str, market_names: List[str]) -> int:
    names_normalized = [_MARKET_NAMES_MAP.get(m, m) for m in market_names]
    return names_normalized.index(market)  # Catch ValueError?


def _add_plus(text: str) -> str:
    """Add initial + if it doesn't exist."""
    if not text[0] in ["+", "-"]:
        return "+" + text
    return text


def _validate_bet_box_odds(bet_box, line_odds: any) -> bool:
    line_odds = _add_plus(str(line_odds))
    if line_odds in bet_box.text:
        logger.debug(green(f"Validation: Odds={line_odds} found in text!"))
        return True
    bet_box_text = bet_box.text.strip().replace("\n", " ")
    logger.warn(red(f"Warning: Odds '{line_odds}' missing from text: '{bet_box_text}'"))
    return False


def _validate_bet_box_value(bet_box, value: any) -> bool:
    if not value:
        return True
    value = str(value)
    if value in bet_box.text.replace("½", ".5"):
        logger.debug(green(f"Validation: value '{value}' found in text'"))
        return True
    bet_box_text = bet_box.text.strip().replace("½", ".5").replace("\n", " ")
    logger.warning(red(f"Warning: value '{value}' missing from text: '{bet_box_text}'"))
    return False



#### --------------- TODO ---------------- ####
#### --------------- TODO ---------------- ####
#### --------------- TODO ---------------- ####
#### --------------- TODO ---------------- ####



def _validate_bet_amount(bet_amount: float) -> float:
    """Click on 'Risk Max Limit' and check amount."""
    # TODO-------------------------------------
    bet_limit = bet_info.get("LIMIT")
    bet_limit_min = bet_info.get("LIMIT_MIN")
    logger.debug(f"Bet Limits: ${bet_limit_min:.2f} - ${bet_limit:.2f}")

    if bet_amount < bet_limit_min:
        logger.warning(red(f"Increasing Bet limit from ${bet_amount} to the min of ${bet_limit_min}."))
        bet_amount = bet_limit_min
    elif bet_amount > bet_limit:
        logger.warning(red(f"Reducing Bet limit from ${bet_amount} to the max of ${bet_limit}."))
        bet_amount = bet_limit
    else:
        logger.debug(green(f"Bet amount = ${bet_amount}"))

    return bet_amount





def _set_bet_amount(driver, bet_amount: float):
    logger.debug(f"Setting bet amount...")
    amount_input = driver.find_element(By.CLASS_NAME, "riskTxtBox")
    amount_input.send_keys(str(bet_amount))
    logger.debug(green(f"Success! Bet amount set to ${bet_amount:.2f}."))
    # TODO - handle case where I don't have enough money
    # TODO - handle case where odds change
    return




# Get balances
"""
fetch("https://api.betonline.eu/customer/api/customer/update-balance", {
  "headers": {
    "accept": "application/json, text/plain, */*",
    "accept-language": "en-US,en;q=0.9",
    "access-control-allow-headers": "Content-Type",
    "access-control-allow-methods": "GET, POST",
    "access-control-allow-origin": "https://api.betonline.eu/customer/api/customer/update-balance",
    "actual-time": "1706891186866",
    "authorization": "Bearer REDACTED",
    "content-type": "application/json",
    "contests": "na",
    "gmt-offset": "-7",
    "gsetting": "bolnasite",
    "iso-time": "2024-02-02T16:26:26.866Z",
    "sec-ch-ua": "\"Not A(Brand\";v=\"99\", \"Google Chrome\";v=\"121\", \"Chromium\";v=\"121\"",
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": "\"macOS\"",
    "sec-fetch-dest": "empty",
    "sec-fetch-mode": "cors",
    "sec-fetch-site": "same-site",
    "utc-offset": "420",
    "utc-time": "Fri, 02 Feb 2024 16:26:26 GMT"
  },
  "referrer": "https://www.betonline.eu/",
  "referrerPolicy": "strict-origin-when-cross-origin",
  "body": null,
  "method": "POST",
  "mode": "cors",
  "credentials": "include"
});
"""

# Bet History
"""
fetch("https://api.betonline.eu/report/api/report/get-bet-history", {
  "headers": {
    "accept": "application/json, text/plain, */*",
    "accept-language": "en-US,en;q=0.9",
    "access-control-allow-headers": "Content-Type",
    "access-control-allow-methods": "GET, POST",
    "access-control-allow-origin": "https://api.betonline.eu/report/api/report/get-bet-history",
    "actual-time": "1706891286147",
    "authorization": "Bearer REDACTED",
    "content-type": "application/json",
    "contests": "na",
    "gmt-offset": "-7",
    "gsetting": "bolnasite",
    "iso-time": "2024-02-02T16:28:06.147Z",
    "sec-ch-ua": "\"Not A(Brand\";v=\"99\", \"Google Chrome\";v=\"121\", \"Chromium\";v=\"121\"",
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": "\"macOS\"",
    "sec-fetch-dest": "empty",
    "sec-fetch-mode": "cors",
    "sec-fetch-site": "same-site",
    "utc-offset": "420",
    "utc-time": "Fri, 02 Feb 2024 16:28:06 GMT"
  },
  "referrer": "https://www.betonline.eu/",
  "referrerPolicy": "strict-origin-when-cross-origin",
  "body": "{\"Id\":null,\"EndDate\":\"2024-02-02T09:28:06.146Z\",\"StartDate\":\"2024-01-03T00:00:00.000Z\",\"Status\":null,\"Product\":null,\"WagerType\":null,\"FreePlayFlag\":null,\"StartPosition\":0,\"TotalPerPage\":100,\"IsDailyFigureReport\":false}",
  "method": "POST",
  "mode": "cors",
  "credentials": "include"
});
"""


# Place bet
"""
fetch("https://api-betslip.betonline.eu/betslip/place-bets", {
  "headers": {
    "accept": "application/json",
    "accept-language": "en-US,en;q=0.9",
    "authorization": "Bearer REDACTED",
    "content-type": "application/json",
    "gsetting": "bolnasite",
    "sec-ch-ua": "\"Not A(Brand\";v=\"99\", \"Google Chrome\";v=\"121\", \"Chromium\";v=\"121\"",
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": "\"macOS\"",
    "sec-fetch-dest": "empty",
    "sec-fetch-mode": "cors",
    "sec-fetch-site": "same-site"
  },
  "referrer": "https://sports.betonline.eu/",
  "referrerPolicy": "strict-origin-when-cross-origin",
  "body": "{\"state\":{\"lines\":[{\"eventId\":490317311,\"marketId\":1,\"selectionId\":341018,\"periodId\":0,\"wagerType\":2,\"overUnder\":0,\"marketType\":0,\"source\":3}],\"straight\":{\"picks\":[{\"lineIndex\":0,\"odds\":300,\"points\":0,\"initialOdds\":300,\"initialPoints\":0,\"toRisk\":1,\"pitcherOption\":-1,\"useFreePlay\":false}]},\"parlay\":{\"picks\":[],\"toRisk\":0},\"robin\":{\"picks\":[],\"robinOptions\":[]},\"teaser\":{\"picks\":[]},\"ifbet\":{\"picks\":[],\"ifBetOptionSelected\":0},\"reverse\":{\"picks\":[]}},\"isConfirmedBet\":true,\"lineChangeOption\":0,\"device\":3}",
  "method": "POST",
  "mode": "cors",
  "credentials": "include"
});


"""
payload = {
    "state": {
        "lines": [{
          "eventId": 490317311,
            "marketId": 1,
            "selectionId": 341018,
            "periodId": 0,
            "wagerType": 2,
            "overUnder": 0,
            "marketType": 0,  # MoneyLine
            "source": 3
                  }], "straight": {
            "picks": [{
                          "lineIndex": 0, "odds": 300, "points": 0, "initialOdds": 300, "initialPoints": 0, "toRisk": 1,
                          "pitcherOption": -1, "useFreePlay": False
                      }]
        }, "parlay": {"picks": [], "toRisk": 0}, "robin": {"picks": [], "robinOptions": []}, "teaser": {"picks": []},
        "ifbet": {"picks": [], "ifBetOptionSelected": 0}, "reverse": {"picks": []}
    }, "isConfirmedBet": True, "lineChangeOption": 0, "device": 3
}

"""
Total - Over
{"newPick":{"line":{"eventId":490317311,"marketId":1,"selectionId":341016,"periodId":0,"wagerType":3,"overUnder":1,"marketType":0,"source":3},"odds":-110,"points":5.5},"lines":[],"parlay":{"picks":[]},"ifbet":{"picks":[],"ifBetOptionSelected":0},"teaser":{"picks":[]}}
Total - Under
{"newPick":{"line":{"eventId":490317311,"marketId":1,"selectionId":341017,"periodId":0,"wagerType":3,"overUnder":2,"marketType":0,"source":3},"odds":-120,"points":5.5},"lines":[],"parlay":{"picks":[],"toRisk":0},"ifbet":{"picks":[],"ifBetOptionSelected":0},"teaser":{"picks":[]}}
Spread
{"newPick":{"line":{"eventId":490317311,"marketId":1,"selectionId":341016,"periodId":0,"wagerType":1,"overUnder":0,"marketType":0,"source":3},"odds":220,"points":-1.5},"lines":[],"parlay":{"picks":[],"toRisk":0},"ifbet":{"picks":[],"ifBetOptionSelected":0},"teaser":{"picks":[]}}
Spread
{"newPick":{"line":{"eventId":490317614,"marketId":1,"selectionId":513,   "periodId":0,"wagerType":1,"overUnder":0,"marketType":0,"source":3},"odds":-107,"points":-6.5},"lines":[],"parlay":{"picks":[]},"ifbet":{"picks":[],"ifBetOptionSelected":0},"teaser":{"picks":[]}}
MoneyLine 1H
{"newPick":{"line":{"eventId":490317614,"marketId":1,"selectionId":513,   "periodId":1,"wagerType":2,"overUnder":0,"marketType":0,"source":3},"odds":-190,"points":0},"lines":[],"parlay":{"picks":[],"toRisk":0},"ifbet":{"picks":[],"ifBetOptionSelected":0},"teaser":{"picks":[],"toRisk":0,"teaserOptionSelected":0}}
MoneyLine 1Q
{"newPick":{"line":{"eventId":490317614,"marketId":1,"selectionId":513,   "periodId":3,"wagerType":2,"overUnder":0,"marketType":0,"source":3},"odds":-162,"points":0},"lines":[],"parlay":{"picks":[],"toRisk":0},"ifbet":{"picks":[],"ifBetOptionSelected":0},"teaser":{"picks":[],"toRisk":0,"teaserOptionSelected":0}}
Spread 1H
{"newPick":{"line":{"eventId":490317614,"marketId":1,"selectionId":514,   "periodId":1,"wagerType":1,"overUnder":0,"marketType":0,"source":3},"odds":-110,"points":3.5},"lines":[],"parlay":{"picks":[],"toRisk":0},"ifbet":{"picks":[],"ifBetOptionSelected":0},"teaser":{"picks":[],"toRisk":0,"teaserOptionSelected":0}}
"""

# Token Auth
"""
fetch("https://api.betonline.eu/api/auth/realms/betonline/protocol/openid-connect/token", {
  "headers": {
    "accept": "*/*",
    "accept-language": "en-US,en;q=0.9",
    "content-type": "application/x-www-form-urlencoded",
    "sec-ch-ua": "\"Not A(Brand\";v=\"99\", \"Google Chrome\";v=\"121\", \"Chromium\";v=\"121\"",
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": "\"macOS\"",
    "sec-fetch-dest": "empty",
    "sec-fetch-mode": "cors",
    "sec-fetch-site": "same-site"
  },
  "referrer": "https://sports.betonline.eu/",
  "referrerPolicy": "strict-origin-when-cross-origin",
  "body": "code=5cfc7dc7-d11b-4ca8-97c8-58a6bbd11a88.40e2d860-0501-43bd-9afd-c4268aae2ec5.86959340-fa8e-47db-b831-f194b3b9b9c9&grant_type=authorization_code&client_id=betonline-web&redirect_uri=https%3A%2F%2Fsports.betonline.eu%2Fsilent-check-sso.html&code_verifier=3E2K1vChQ0eNxjOkEUilE4GvUpDmzAdeeetOAd79xYBF7HECV468C1mMHdUY1kfC46LW4hHbPTjUQBipzc0sjgCRwIILFBL9",
  "method": "POST",
  "mode": "cors",
  "credentials": "include"
});
"""

"""
fetch("https://api.betonline.eu/api/auth/realms/betonline/protocol/openid-connect/token", {
  "headers": {
    "accept": "*/*",
    "accept-language": "en-US,en;q=0.9",
    "content-type": "application/x-www-form-urlencoded",
    "sec-ch-ua": "\"Not A(Brand\";v=\"99\", \"Google Chrome\";v=\"121\", \"Chromium\";v=\"121\"",
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": "\"macOS\"",
    "sec-fetch-dest": "empty",
    "sec-fetch-mode": "cors",
    "sec-fetch-site": "same-site"
  },
  "referrer": "https://www.betonline.eu/",
  "referrerPolicy": "strict-origin-when-cross-origin",
  "body": "grant_type=refresh_token&refresh_token=eyJhbGciOiJIUzI1NiIsInR5cCIgOiAiSldUIiwia2lkIiA6ICI0MmVjYWRjZC00MjBiLTQ0MGItODFhMC1kNGZmZThiOWNhNWQifQ.eyJleHAiOjE3MDgyODc1NjEsImlhdCI6MTcwODAyODM2MSwianRpIjoiZTE1MDg2NmEtZjkwZS00NTA5LTlhYzUtMzEwNjBhMzZiMWY3IiwiaXNzIjoiaHR0cHM6Ly9hcGkuYmV0b25saW5lLmV1L2FwaS9hdXRoL3JlYWxtcy9iZXRvbmxpbmUiLCJhdWQiOiJodHRwczovL2FwaS5iZXRvbmxpbmUuZXUvYXBpL2F1dGgvcmVhbG1zL2JldG9ubGluZSIsInN1YiI6ImY6NmRmMjgzYWMtNWE0NC00OTE0LWEwZjQtMTdhMTcwZmQ5ZTEwOkI0ODQ2ODYzIiwidHlwIjoiUmVmcmVzaCIsImF6cCI6ImJldG9ubGluZS13ZWIiLCJub25jZSI6IjQ2NGUxYzAzLTVjYzgtNDBkNC1iN2JmLWE5ZDM0MzZhYjkwOCIsInNlc3Npb25fc3RhdGUiOiI0MGUyZDg2MC0wNTAxLTQzYmQtOWFmZC1jNDI2OGFhZTJlYzUiLCJzY29wZSI6Im9wZW5pZCBwcm9maWxlIGVtYWlsIn0.WCoflU6O1wpT42USFM1UyRs46GTlX8drM5MWIsQkngw&client_id=betonline-web",
  "method": "POST",
  "mode": "cors",
  "credentials": "include"
});
"""
from src.betonline.bet import *
import json
import requests
# body = "grant_type=refresh_token&refresh_token=eyJhbGciOiJIUzI1NiIsInR5cCIgOiAiSldUIiwia2lkIiA6ICI0MmVjYWRjZC00MjBiLTQ0MGItODFhMC1kNGZmZThiOWNhNWQifQ.eyJleHAiOjE3MDgzMTA0MzEsImlhdCI6MTcwODA1MTIzMSwianRpIjoiMjFmNGJjYjQtNWFlMC00Nzk0LWJhMTktYWJiNjE0MjQxMjY3IiwiaXNzIjoiaHR0cHM6Ly9hcGkuYmV0b25saW5lLmV1L2FwaS9hdXRoL3JlYWxtcy9iZXRvbmxpbmUiLCJhdWQiOiJodHRwczovL2FwaS5iZXRvbmxpbmUuZXUvYXBpL2F1dGgvcmVhbG1zL2JldG9ubGluZSIsInN1YiI6ImY6NmRmMjgzYWMtNWE0NC00OTE0LWEwZjQtMTdhMTcwZmQ5ZTEwOkI0ODQ2ODYzIiwidHlwIjoiUmVmcmVzaCIsImF6cCI6ImJldG9ubGluZS13ZWIiLCJub25jZSI6IjVhNGM0ODUwLTZkNzQtNGM5OC04ZmVhLTEzYmU0MjJjMmRjYyIsInNlc3Npb25fc3RhdGUiOiI0MzUxNDk2MC02ZjZiLTQ4MGQtOGU0YS05NGFlMGUyYzkxOTEiLCJzY29wZSI6Im9wZW5pZCBwcm9maWxlIGVtYWlsIn0.oV4oU7ixPCPbI55rwaP9z8AtCjKVwfyQVx-zjNAJRzY&client_id=betonline-web"
# body = "code=3d67cb56-77fb-4c81-bf68-91f27dd59234.43514960-6f6b-480d-8e4a-94ae0e2c9191.86959340-fa8e-47db-b831-f194b3b9b9c9&grant_type=authorization_code&client_id=betonline-web&redirect_uri=https%3A%2F%2Fwww.betonline.eu%2F&code_verifier=q2p6jB9CrF3GA8GIzGdUKUNCh3pvr786AAKpUncxFMSGzgDYhFTA0IAok0oruNkeaT3kNtJwrWAbOQ4jwgypXieEsZ8SmIfe"

with open(".betonline_auth_token", "r") as f:
    data = json.load(f)

body = f"grant_type=refresh_token&refresh_token={data['refresh_token']}&client_id=betonline-web"
headers = {k: v for k,v in bo.HEADERS.items()}
headers["Content-Type"] = "application/x-www-form-urlencoded"

resp = requests.post("https://api.betonline.eu/api/auth/realms/betonline/protocol/openid-connect/token", data=body, headers=headers,)
if resp.status_code != 200:
    print(resp)
    print(resp.text)

with open(".betonline_auth_token", "w") as f:
    json.dump(resp.json(), f, indent=4)



with open(".betonline_auth_token", "r") as f:
    data = json.load(f)

# Check token
headers = {k: v for k,v in bo.HEADERS.items()}
headers["Authorization"] = f"Bearer {data['access_token']}"
resp = requests.post("https://api.betonline.eu/customer/api/customer/update-balance", headers=headers)
print(resp)



# HERITAGE
HERITAGE_WSS_GET = "https://sys-wss.heritagesports.eu/socket.io/?EIO=3&transport=polling&t=OsokSnq"

headers = {k: v for k,v in bo.HEADERS.items()}
headers.pop("Content-Type")
resp = requests.get(HERITAGE_WSS_GET, headers=headers)

WSS_URL = f"https://sys-wss.heritagesports.eu/socket.io/?EIO=3&transport=polling&t=OsokSsF&sid={resp.text[12:32]}"