
# For testing - import first
import grequests

import json
import re
import time

from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.by import By

from src.bet import browsers, auth, config



# PARAMS:
bet_amount = 100
url = "https://www.betus.com.pa/sportsbook/nba/pistons-vs-cavaliers/"
market = "Total"
line_name = "Over".title()  # title case the line name
line_odds = "-110"
line_value = "232"


_MONEYLINE_MATCHES = ["Money Line", "MoneyLine"]
_SPREAD_MATCHES = ["Game Hcp"]
_TOTAL_MATCHES = ["Total"]


_MARKET_TITLE_MATCHES = {
    "MoneyLine": ["Money Line Game", "Money Line Fight Lines"],
    "Point Spread": ["Puck Line Game", "Point Spread Game", "Game Hcp Game", "Handicap Game"],
    "Total": ["Total Game", "Total Fight Lines"],
}


def find_market_box(boxes, market) -> WebElement:
    market_title_matches = _MARKET_TITLE_MATCHES[market]
    for box in boxes:
        title = box.find_element(By.CLASS_NAME, "main-markets-title").text.strip()
        if title in market_title_matches:
            return box
    all_titles = [box.find_element(By.CLASS_NAME, "main-markets-title").text for box in boxes]
    raise RuntimeError(f"No box found matching market: {market}. Box titles: {all_titles}")


def is_moneyline_bet(title: str) -> bool:
    return any([match.lower() in title.lower() for match in _MONEYLINE_MATCHES])


def is_spread_bet(title: str) -> bool:
    return any([match.lower() in title.lower() for match in _SPREAD_MATCHES])


def is_total_bet(title: str) -> bool:
    return any([match.lower() in title.lower() for match in _TOTAL_MATCHES])


def get_bet_box(market_box, market: str, line_name: str):
    bet_boxes = market_box.find_elements(By.CLASS_NAME, "main-markets-component")
    if market == "Point Spread":
        # Line name will be team name so we have to get the index of the name
        team1 = market_box.find_element(By.ID, "team-name-1").text.strip()
        team2 = market_box.find_element(By.ID, "team-name-2").text.strip()
        if line_name.lower() in team1.lower():
            return bet_boxes[0]
        if line_name.lower() in team2.lower():
            return bet_boxes[1]
        raise ValueError(f"Couldn't match line name: '{line_name}' with teams: ['{team1}', '{team2}']")
    # Otherwise, It's MoneyLine or Total
    for bet_box in bet_boxes:
        if line_name.lower() in bet_box.text.lower():
            return bet_box
    bet_box_text = [b.text.strip().replace("\n", " ") for b in bet_boxes]
    raise ValueError(f"Couldn't match line name: '{line_name}' with text: {bet_box_text}")


def _add_plus(text: str) -> str:
    """Add initial + if it doesn't exist."""
    if not text[0] in ["+", "-"]:
        return "+" + text
    return text


def _validate_bet_box_odds(bet_box, line_odds: any) -> bool:
    line_odds = _add_plus(str(line_odds))
    if line_odds in bet_box.text:
        return True
    bet_box_text = bet_box.text.strip().replace("\n", " ")
    print(f"Warning: Odds '{line_odds}' missing from text: '{bet_box_text}'")
    return False


def _validate_bet_box_value(bet_box, value: any) -> bool:
    if not value:
        return True
    value = str(value)
    if value in bet_box.text.replace("½", ".5"):
        return True
    bet_box_text = bet_box.text.strip().replace("½", ".5").replace("\n", " ")
    print(f"Warning: value '{value}' missing from text: '{bet_box_text}'")
    return False


authb = auth.AuthBackend(username="2436675", password="BackingTumbling21")
driver = browsers.get_browser(headless=False, proxy=False)
driver = authb.authenticate_agent(driver)

if driver.current_url != url:
    driver.get(url)

markets_selector = EC.presence_of_element_located((By.CLASS_NAME, "main-markets-container"))
WebDriverWait(driver, 5).until(markets_selector)

boxes = driver.find_elements(
    By.CLASS_NAME,
    "main-markets-container",
)

market_box = find_market_box(boxes, market)
bet_box = get_bet_box(market_box, market, line_name)
_validate_bet_box_odds(bet_box, line_odds)
_validate_bet_box_value(bet_box, line_value)
bet_box.click()

bet_slip_selector = EC.presence_of_element_located((By.CLASS_NAME, "riskTxtBox"))
WebDriverWait(driver, 5).until(bet_slip_selector)

# bet_boxes[0] = First team
# bet_boxes[-1] = Other team

# Figure out bet limits
time.sleep(5)


def get_bet_info(driver) -> dict:
    pattern = r"bettingEngine\.Push\('(\{.*?\})'\);"
    body = driver.find_elements(By.TAG_NAME, "script")
    if not sum(["bettingEngine.Push" in x.get_attribute("innerHTML") for x in body]):
        driver.refresh()
        time.sleep(1)
    bb = [x.get_attribute("innerHTML") for x in body if "bettingEngine.Push" in x.get_attribute("innerHTML")][0]
    match = re.search(pattern, bb).group(1)
    dict_str = match.replace("'", '"')
    return json.loads(dict_str)

bet_info = get_bet_info(driver)
# will have "LIMIT" key
bet_limit = bet_info.get("LIMIT")
bet_limit_min = bet_info.get("LIMIT_MIN")
print(f"Bet Limits: ${bet_limit_min:.2f} - ${bet_limit:.2f}")


if bet_amount > bet_limit:
    print(f"Reducing Bet limit from ${bet_amount} to the max of ${bet_limit}.")
    bet_amount = bet_limit

amount_input = driver.find_element(By.CLASS_NAME, "riskTxtBox")
amount_input.send_keys(str(bet_amount))
confirm_button = driver.find_element(By.CLASS_NAME, "confirm-button")
confirm_button.click()

# Check if it worked
confirm_element = EC.presence_of_element_located((By.ID, "confirmSlip"))
WebDriverWait(driver, 5).until(confirm_element)

confirm_element = driver.find_element(By.ID, "confirmSlip")
resp_text = confirm_element.find_element(By.CLASS_NAME, "readback-wagers").text.strip()
print(f"Response: {resp_text}")
