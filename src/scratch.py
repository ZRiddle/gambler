
from src.websites.betonline import *

VALIDATE_URL = "https://api-offering.betonline.ag/api/offering/sports/validate-url"
PAYLOAD = {"sport":"basketball", "league":"south-korea", "scheduleText":"south-korea-kbl"}

s = requests.Session()
s.headers = HEADERS
resp = s.post(VALIDATE_URL, json=PAYLOAD)
print(resp.ok)
print(resp.json())

PAYLOAD["filterTime"] = 0

resp = s.post(SCHEDULE_TEXT_URL, json=PAYLOAD)
print(resp.ok)
KOREA_URL = "https://sports.betonline.ag/sportsbook/basketball/south-korea/south-korea-kbl"


# from src.websites.betonline import *
from src.bet.browsers import get_browser
KOREA_URL = "https://sports.betonline.ag/sportsbook/basketball/south-korea/south-korea-kbl"


def _fix_header_key(header_key: str) -> str:
    """Fix header string. 'user-agent' -> 'User-Agent'."""
    return "-".join([h.capitalize() for h in header_key.split("-")])


_HH = None


def interceptor(req):
    global _HH
    _HH = req.headers
    print(type(req.headers))
    print(req.headers)
    # del request.headers['Referer']  # Delete the header first
    # del req.headers['sec-ch-ua-mobile']  # Delete the header firs
    # req.headers['sec-ch-ua-mobile'] = '?1'

# sport = leagues.Sport.BOXING
# league_list = get_leagues_from_menu(sport)
# league = league_list[0]

driver = get_browser(headless=True, proxy=True)
driver.request_interceptor = interceptor
driver.fullscreen_window()
time.sleep(2)
driver.get(KOREA_URL)
time.sleep(2)
driver.save_screenshot('test.png')


# Undetected Broswer
from src.bet.browsers import get_browser
KOREA_URL = "https://sports.betonline.ag/sportsbook/basketball/croatia/croatia-a1-liga"
# driver = uc.Chrome(headless=True, use_subprocess=False)


leagues = get_leagues_from_menu(leagues.Sport.MMA)


driver = get_browser(headless=True)

soups = {}

for league in leagues[:3]:
    time.sleep(0.6)
    print(f"Running league: {league}")
    driver.get(league.url)
    driver.save_screenshot(f'{league.schedule_text}-0.png')
    markets_selector = EC.presence_of_element_located((By.CLASS_NAME, 'marketsBoard'))
    WebDriverWait(driver, 5).until(markets_selector)
    time.sleep(0.5)  # Wait for all buttons to load
    button_section = driver.find_element(By.CLASS_NAME, "MuiTabs-flexContainer")
    buttons = [b for b in button_section.find_elements(By.CLASS_NAME, "MuiButtonBase-root")]
    for button in buttons:
        time.sleep(0.1)
        button.click()
        markets_selector = EC.presence_of_element_located((By.CLASS_NAME, 'marketsBoard'))
        WebDriverWait(driver, 5).until(markets_selector)
        soups[button.text.strip()] = bs4.BeautifulSoup(
            driver.find_element(By.TAG_NAME, "html").get_attribute("innerHTML"), "html.parser"
        )
    driver.save_screenshot(f'{league.schedule_text}-1.png')


# get url
# driver.get('https://abrahamjuliot.github.io/creepjs/')  # test fingerprint
driver.get(KOREA_URL)
time.sleep(2)
driver.save_screenshot('test.png')


driver.quit()  # Execute on the End!
