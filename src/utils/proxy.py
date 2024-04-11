"""Proxy."""
from src import global_config as conf

_SMART_PROXY_URL = 'https://ip.smartproxy.com/json'
_USERNAME = 'spntsfu4rb'
_PASSWORD = '3CafQt1m3yhpPaS3zg'


def get_smart_proxy_url() -> str:
    return f"https://{_USERNAME}:{_PASSWORD}@gate.smartproxy.com:10000"


def get_smart_proxy_dict() -> dict:
    if not conf.PROXY_IS_ACTIVE:
        return {}
    proxy = get_smart_proxy_url()
    return {
        "http": proxy,
        "https": proxy,
    }
