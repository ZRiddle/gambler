"""Gets the browser's given the user's input"""

import atexit
import time

from selenium_profiles.webdriver import Chrome
from selenium_profiles.profiles import profiles
from seleniumwire.webdriver import ChromeOptions

from src.bet import config
from src.utils.proxy import get_smart_proxy_url

_DRIVER: Chrome = None
_DRIVER_CREATED_AT: float = 0
_MAX_DRIVER_AGE_SECONDS = 3600  # 1 hour


def _is_driver_expired() -> bool:
    """Check if the driver has exceeded max age."""
    if _DRIVER_CREATED_AT == 0:
        return False
    return (time.time() - _DRIVER_CREATED_AT) > _MAX_DRIVER_AGE_SECONDS


def get_new_browser(headless: bool = True, proxy: bool = False, *args, **kwargs) -> Chrome:
    """Kill the old one and get a new one."""
    global _DRIVER
    if _DRIVER is not None:
        _DRIVER.quit()
        _DRIVER = None
    return get_browser(headless, proxy, args, kwargs)


def get_browser(headless: bool = True, proxy: bool = False, *args, **kwargs) -> Chrome:
    """
    Gets a browser based on the name with the ability to pass in additional arguments.
    Auto-recycles after max age.
    """
    global _DRIVER, _DRIVER_CREATED_AT

    # Recycle if expired
    if _DRIVER is not None and _is_driver_expired():
        print(f"Browser exceeded max age ({_MAX_DRIVER_AGE_SECONDS}s), recycling...")
        shutdown()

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
    _DRIVER_CREATED_AT = time.time()
    return driver


def shutdown():
    """Shut down browser with robust cleanup: quit -> wait -> kill."""
    global _DRIVER, _DRIVER_CREATED_AT
    if _DRIVER is not None:
        print("Shutting down browser")
        try:
            _DRIVER.quit()
            print("Successfully shut down browser")
        except Exception as e:
            print(f"quit() failed: {e}, trying to kill process...")
            try:
                pid = _DRIVER.service.process.pid
                import os
                import signal
                # Wait briefly then force kill
                time.sleep(2)
                os.kill(pid, signal.SIGKILL)
                print(f"Force-killed browser process {pid}")
            except Exception as e2:
                print(f"Force kill also failed: {e2}")
        _DRIVER = None
        _DRIVER_CREATED_AT = 0


# Guarantee cleanup on exit
atexit.register(shutdown)
