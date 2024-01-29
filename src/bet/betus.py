
import json
import re
import time

from selenium.webdriver.common.by import By

from src.bet import browsers, auth, config

# PARAMS:
bet_amount = 200
url = "https://www.betus.com.pa/sportsbook/nhl/predators-vs-senators/"
line_name = "Senators".title()
line_odds = "-110"


_MONEYLINE_MATCHES = ["Money Line", "MoneyLine"]
_SPREAD_MATCHES = ["Game Hcp"]
_TOTAL_MATCHES = ["Total"]


def is_moneyline_bet(title: str) -> bool:
    return any([match.lower() in title.lower() for match in _MONEYLINE_MATCHES])


def is_spread_bet(title: str) -> bool:
    return any([match.lower() in title.lower() for match in _SPREAD_MATCHES])


def is_total_bet(title: str) -> bool:
    return any([match.lower() in title.lower() for match in _TOTAL_MATCHES])


authb = auth.AuthBackend(username="2436675", password="Q1w2e3r4", cookies="cookies.txt")
driver = browsers.get_browser(name='chrome', headless=False, proxy={})
driver = authb.authenticate_agent(driver)

time.sleep(config['implicit_wait'])

if driver.current_url != url:
    driver.get(url)

time.sleep(config['implicit_wait'])

boxes = driver.find_elements(
    By.CLASS_NAME,
    "main-markets-container",
)
box_titles = [box.find_element(By.CLASS_NAME, "main-markets-title").text for box in boxes]

# boxes[0] = MoneyLine
# boxes[1] = Spread
# boxes[2] = Total

box_idx = 0  # MoneyLine
bet_boxes = boxes[box_idx].find_elements(By.CLASS_NAME, "team-name")
bet_box = [b for b in bet_boxes if line_name in b.text][0]
bet_box.click()
# bet_boxes[0] = First team
# bet_boxes[-1] = Other team

# Figure out bet limits
time.sleep(5)

updated_text = driver.execute_script("return document.documentElement.outerHTML")
body = updated_text.find_elements(By.TAG_NAME, "script")
sum(["bettingEngine.Push" in x.get_attribute("innerHTML") for x in body])
bb = [x.get_attribute("innerHTML") for x in body if "bettingEngine.Push" in x.get_attribute("innerHTML")][0]

pattern = r"bettingEngine\.Push\('(\{.*?\})'\);"

match = re.search(pattern, bb).group(1)
dict_str = match.replace("'", '"')
data_dict = json.loads(dict_str)
# will have "LIMIT" key
bet_limit = data_dict.get("LIMIT")
bet_limit_min = data_dict.get("LIMIT_MIN")
print(f"Bet Limits: ${bet_limit_min:.2f} - ${bet_limit:.2f}")

amount_input = driver.find_element(By.CLASS_NAME, "riskTxtBox")
if bet_amount > bet_limit:
    print(f"Bet limit is {bet_limit}.")
    bet_amount = bet_limit
amount_input.send_keys(str(bet_amount))
confirm_button = driver.find_element(By.CLASS_NAME, "confirm-button")
# Somehow check if it worked?
