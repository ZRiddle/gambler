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

