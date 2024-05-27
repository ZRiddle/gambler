"""Gets the browser's given the user's input"""

from selenium_profiles.webdriver import Chrome
from selenium_profiles.profiles import profiles
from seleniumwire.webdriver import ChromeOptions

from tools.bet import config
from tools.utils.proxy import get_smart_proxy_url

_DRIVER: Chrome = None


def get_new_browser(headless: bool = True, proxy: bool = False, *args, **kwargs) -> Chrome:
    """Kill the old one and get a new one."""
    global _DRIVER
    if _DRIVER is not None:
        _DRIVER.quit()
    return get_browser(headless, proxy, args, kwargs)


def get_browser(headless: bool = True, proxy: bool = False, *args, **kwargs) -> Chrome:
    """
    Gets a browser based on the name with the ability to pass in additional arguments
    """
    global _DRIVER
    if _DRIVER is not None and _DRIVER.service.is_connectable():
        return _DRIVER
    profile = profiles.Windows()
    if proxy:
        profile["proxy"] = {
            "proxy": get_smart_proxy_url()
        }
    options = ChromeOptions()
    if headless:
        options.add_argument("--headless=new")
    options.add_argument('--profile-directory=Default')
    options.add_argument('--no-sandbox')
    options.add_argument('--window-size=1920,1080')
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument('--disable-gpu')

    driver = Chrome(profile, options=options, injector_options=True, uc_driver=False)
    driver.implicitly_wait(config['implicit_wait'])
    _DRIVER = driver
    return driver


def shutdown():
    global _DRIVER
    if _DRIVER is not None:
        print("Shutting down browser")
        try:
            windows = _DRIVER.window_handles
            for w in windows:
                _DRIVER.switch_to.window(w)
                _DRIVER.close()

            _DRIVER.quit()
            print("Successfully shut down browser")
        except Exception as e:
            print(f"Error shutting down browser: {e}")
            pass
