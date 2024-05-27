"""Proxy."""
import os
from tools import global_config as conf

_SMART_PROXY_URL = 'https://ip.smartproxy.com/json'
_USERNAME = os.environ.get('SMART_PROXY_USERNAME')
_PASSWORD = os.environ.get('SMART_PROXY_PASSWORD')


def get_smart_proxy_url() -> str:
    return f"https://{_USERNAME}:{_PASSWORD}@gate.smartproxy.com:10000"


def get_smart_proxy_dict() -> dict:
    if not conf.PROXY_IS_ACTIVE or not _USERNAME or not _PASSWORD:
        return {}
    proxy = get_smart_proxy_url()
    return {
        "http": proxy,
        "https": proxy,
    }
