"""
# Pending wagers
# https://www.betus.com.pa/myhistory/pending-wagers.aspx
"""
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

from tools.bet import browsers, auth, logger
from tools.bet.utils import red, green, bold


txn_history_url = "https://www.betus.com.pa/myhistory/wager-history.aspx"


_MONEYLINE_MATCHES = ["Money Line", "MoneyLine"]
_SPREAD_MATCHES = ["Game Hcp"]
_TOTAL_MATCHES = ["Total"]


_MARKET_TITLE_MATCHES = {
    "MoneyLine": ["Money Line Game", "Money Line Fight Lines"],
    "Point Spread": ["Puck Line Game", "Point Spread Game", "Game Hcp Game", "Handicap Game"],
    "Total": ["Total Game", "Total Fight Lines"],
}

_BETUS_USERNAME = "BETUS_USERNAME"
_BETUS_PASSWORD = "BETUS_PASSWORD"


class BetUsWebPage:
    """BetUS Web Page."""

    def __init__(self):

        self.driver = self._setup_driver()

    def _setup_driver(self):
        authb = auth.AuthBackend(
            site="betus",
            username=os.environ[_BETUS_USERNAME],
            password=os.environ[_BETUS_PASSWORD],
        )
        logger.debug("Setting up browser...")
        driver = browsers.get_browser(headless=False, proxy=False)
        logger.debug("Logging in...")
        return authb.authenticate_agent(driver)

    def click_myacc(self):
        self.driver.find_element(By.CLASS_NAME, "btn-myaccount").click()

    def get_balance(self):
        """Get balance.

        user-balance str = 'Cash: $380.19\nFP: $0.00'
        """
        balance_str = self.driver.find_element(By.CLASS_NAME, "user-balance")
        cash, fp = balance_str.text.split("\n")
        return {
            "cash": float(cash.split("$")[1]),
            "fp": float(fp.split("$")[1]),
        }

def place_bet(
    game_url: str,
    market_name: str,
    line_name: str,
    line_odds: Union[str, int],
    line_value: str,
    bet_amount: float = 5.0,
    no_prompt: bool = False,
):
    """Place a bet on BetUS.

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

    _find_and_click_bet(driver, market_name, line_name, line_odds, line_value)
    time.sleep(2)

    bet_info = get_bet_info(driver)
    bet_amount = _validate_bet_amount(bet_amount, bet_info)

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


def _set_bet_amount(driver, bet_amount: float):
    logger.debug(f"Setting bet amount...")
    amount_input = driver.find_element(By.CLASS_NAME, "riskTxtBox")
    amount_input.send_keys(str(bet_amount))
    logger.debug(green(f"Success! Bet amount set to ${bet_amount:.2f}."))
    # TODO - handle case where I don't have enough money
    # TODO - handle case where odds change
    return


def _find_and_click_bet(driver, market_name: str, line_name: str, line_odds: str, line_value: str):
    logger.debug(f"Waiting for page to load...")
    markets_selector = ec.presence_of_element_located((By.CLASS_NAME, "main-markets-container"))
    WebDriverWait(driver, 5).until(markets_selector)

    logger.debug(f"Searching for bet...")
    boxes = driver.find_elements(
        By.CLASS_NAME,
        "main-markets-container",
    )

    market_box = find_market_box(boxes, market_name)
    bet_box = get_bet_box(market_box, market_name, line_name)
    _validate_bet_box_odds(bet_box, line_odds)
    _validate_bet_box_value(bet_box, line_value)
    bet_box.click()
    logger.debug(green("Bet clicked!"))
    logger.debug("Waiting for bet slip pop-up...")

    bet_slip_selector = ec.presence_of_element_located((By.CLASS_NAME, "riskTxtBox"))
    WebDriverWait(driver, 5).until(bet_slip_selector)


def _validate_bet_amount(bet_amount: float, bet_info: dict) -> float:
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
    logger.debug("Searching for line...")
    bet_boxes = market_box.find_elements(By.CLASS_NAME, "main-markets-component")
    if market == "Point Spread":
        # Line name will be team name, so we have to get the index of the name
        team1 = market_box.find_element(By.ID, "team-name-1").text.strip()
        team2 = market_box.find_element(By.ID, "team-name-2").text.strip()
        if line_name.lower() in team1.lower():
            logger.debug(green(f"Found line '{line_name}' in '{team1}'"))
            return bet_boxes[0]
        if line_name.lower() in team2.lower():
            logger.debug(green(f"Found line '{line_name}' in '{team2}'"))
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


def get_bet_info(driver) -> dict:
    pattern = r"bettingEngine\.Push\('(\{.*?\})'\);"
    body = driver.find_elements(By.TAG_NAME, "script")

    if not sum(["bettingEngine.Push" in x.get_attribute("innerHTML") for x in body]):
        driver.refresh()
        time.sleep(1)
        body = driver.find_elements(By.TAG_NAME, "script")
        time.sleep(0.5)
    bb = [x.get_attribute("innerHTML") for x in body if "bettingEngine.Push" in x.get_attribute("innerHTML")][0]
    match = re.search(pattern, bb).group(1)
    dict_str = match.replace("'", '"')
    return json.loads(dict_str)
