"""Gets the browser's given the user's input"""
from selenium.webdriver.chrome.options import Options as ChromeOptions

# Webdriver managers
from selenium.webdriver.chrome.service import Service as ChromeService
from webdriver_manager.chrome import ChromeDriverManager

from seleniumwire import webdriver

import undetected_chromedriver as uc

from src.bet import config
from src.bet.proxy_auth_extension.proxy_auth_extension import generate_proxy_auth_extension


def get_browser(*args, **kwargs) -> webdriver:
    """
    Gets a browser based on the name with the ability to pass in additional arguments
    """

    # get the web driver for the browser
    driver_to_use = uc.Chrome

    # gets the options for the browser

    # combines them together into a completed driver
    service = ChromeService(ChromeDriverManager().install())
    driver = driver_to_use(service=service, options=chrome_defaults)
    driver.implicitly_wait(config['implicit_wait'])

    return driver


def chrome_defaults(*args, headless: bool = False, proxy: dict = None, **kwargs) -> ChromeOptions:
    """
    Creates Chrome with Options
    """

    options = ChromeOptions()

    ## regular
    user_agent = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/60.0.3112.50 Safari/537.36'

    options.add_argument(f'User-Agent={user_agent}')
    options.add_argument('--profile-directory=Default')
    options.add_argument('--no-sandbox')
    options.add_argument('--window-size=1920,1080')
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument('--disable-gpu')

    ## experimental
    # options.add_experimental_option('excludeSwitches', ['enable-automation'])
    # options.add_experimental_option('useAutomationExtension', False)

    ## add english language to avoid languages translation error
    options.add_argument("--lang=en")

    # headless
    if headless:
        options.add_argument('--headless=new')
    if proxy:
        if 'user' in proxy.keys() and 'pass' in proxy.keys():
            # This can fail if you are executing the function more than once in the same time
            extension_file = 'temp_proxy_auth_extension.zip'
            generate_proxy_auth_extension(proxy['host'], proxy['port'], proxy['user'], proxy['pass'], extension_file)
            options.add_extension(extension_file)
        else:
            options.add_argument(f'--proxy-server={proxy["host"]}:{proxy["port"]}')

    return options


