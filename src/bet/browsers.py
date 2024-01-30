"""Gets the browser's given the user's input"""
from selenium.webdriver.chrome.options import Options as ChromeOptions


from selenium_profiles.webdriver import Chrome
from selenium_profiles.profiles import profiles
from seleniumwire import webdriver

from src.bet import config
from src.bet.proxy_auth_extension.proxy_auth_extension import generate_proxy_auth_extension


def get_browser(headless: bool = True, proxy: dict = None, *args, **kwargs) -> webdriver:
    """
    Gets a browser based on the name with the ability to pass in additional arguments
    """

    profile = profiles.Windows()
    options = webdriver.ChromeOptions()
    if headless:
        options.add_argument("--headless=new")
    options.add_argument('--profile-directory=Default')
    options.add_argument('--no-sandbox')
    options.add_argument('--window-size=1920,1080')
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument('--disable-gpu')

    # TODO - support proxies
    if proxy:
        if 'user' in proxy.keys() and 'pass' in proxy.keys():
            # This can fail if you are executing the function more than once in the same time
            extension_file = 'temp_proxy_auth_extension.zip'
            generate_proxy_auth_extension(proxy['host'], proxy['port'], proxy['user'], proxy['pass'], extension_file)
            options.add_extension(extension_file)
        else:
            options.add_argument(f'--proxy-server={proxy["host"]}:{proxy["port"]}')

    driver = Chrome(profile, options=options, uc_driver=False)
    driver.implicitly_wait(config['implicit_wait'])

    return driver
