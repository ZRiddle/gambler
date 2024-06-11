"""Proxy."""
import logging
import grequests
import requests

from src import global_config as conf
from src.bet.utils import yellow, red

_LAST_PUBLIC_IP = None

logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

formatter = logging.Formatter(
    '%(asctime)s \x1b[36m[Proxy]\x1b[0m %(message)s',
    datefmt='[%H:%M:%S]'
)

stream_handler = logging.StreamHandler()
stream_handler.setLevel(logging.DEBUG)
stream_handler.setFormatter(formatter)
logger.addHandler(stream_handler)


def get_smart_proxy_url() -> str:
    return f"https://{conf.Proxy.USERNAME}:{conf.Proxy.PASSWORD}@{conf.Proxy.URL}:{conf.Proxy.PORT}"


def get_smart_proxy_dict(use_proxy: bool = conf.Proxy.IS_ACTIVE) -> dict:
    """Get the proxy dict."""
    if not use_proxy:
        return {}
    if not conf.Proxy.IS_ACTIVE or not conf.Proxy.USERNAME or not conf.Proxy.PASSWORD:
        return {}
    proxy = get_smart_proxy_url()
    return {
        "http": proxy,
        "https": proxy,
    }


def keep_alive():
    """Use the proxy to keep the connection alive."""
    global _LAST_PUBLIC_IP
    current_ip = get_public_ip()
    if _LAST_PUBLIC_IP is None:
        logger.info(f"Public IP: {current_ip}")
    elif _LAST_PUBLIC_IP != current_ip and current_ip is not None:
        logger.warning(yellow(f"Public IP changed from {_LAST_PUBLIC_IP} to {current_ip}."))
    if current_ip is not None:
        _LAST_PUBLIC_IP = current_ip


def get_public_ip(use_proxy: bool = conf.Proxy.IS_ACTIVE):
    proxies = get_smart_proxy_dict(use_proxy=use_proxy)
    try:
        resp = requests.get("https://jsonip.com", proxies=proxies)
        return resp.json()["ip"]
    except Exception as e:
        logger.error(red(f"Failed to get public IP: {e}"))
        return None


if __name__ == "__main__":
    import datetime as dt
    import time

    proxies = get_smart_proxy_dict()
    # print(proxies)
    response = requests.get("https://jsonip.com", proxies=proxies)
    ip = response.json()["ip"]
    while True:
        print(f"[{dt.datetime.now()}] Your public IP is:", ip)
        time.sleep(60)

