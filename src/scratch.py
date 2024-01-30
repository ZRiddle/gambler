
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

driver = get_browser("chrome", headless=True)
driver.request_interceptor = interceptor
driver.fullscreen_window()
time.sleep(2)
driver.get(KOREA_URL)
time.sleep(2)
driver.save_screenshot('test.png')


# Undetected Broswer
from src.bet.browsers import get_browser
KOREA_URL = "https://sports.betonline.ag/sportsbook/basketball/south-korea/south-korea-kbl"
# driver = uc.Chrome(headless=True, use_subprocess=False)

driver = get_browser("chrome", headless=True)

driver.get(KOREA_URL)
driver.save_screenshot('test.png')

driver.get('https://nowsecure.nl')
driver.save_screenshot('nowsecure.png')



from selenium_profiles.webdriver import Chrome
from selenium_profiles.profiles import profiles
from selenium.webdriver.common.by import By  # locate elements
from seleniumwire import webdriver


profile = profiles.Windows()
options = webdriver.ChromeOptions()
options.add_argument("--headless=new")
driver = Chrome(profile, options=options, uc_driver=False)

# get url
driver.get('https://abrahamjuliot.github.io/creepjs/')  # test fingerprint

driver.quit()  # Execute on the End!


####
from selenium_profiles.webdriver import Chrome
from selenium_profiles.profiles import profiles
from selenium_driverless.webdriver import ChromeOptions
from selenium_driverless.types.by import By

profile = profiles.Windows()  # or .Android
options = ChromeOptions()
# options.add_argument("--headless=new")
driver = Chrome(profile, options=options, driverless_options=True)

# get url
driver.get('https://nowsecure.nl#relax')  # test fingerprint

driver.quit()  # Execute on the End!