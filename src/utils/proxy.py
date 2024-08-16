"""Proxy."""
import logging
import grequests
import requests

from src.bet.utils import yellow, red

_ALL_PROXIES = []
_LAST_PUBLIC_IP = None

proxy_logger = logging.getLogger(__name__)
proxy_logger.setLevel(logging.DEBUG)

formatter = logging.Formatter(
    '%(asctime)s \x1b[36m[Proxy]\x1b[0m %(message)s',
    datefmt='[%H:%M:%S]'
)

stream_handler = logging.StreamHandler()
stream_handler.setLevel(logging.DEBUG)
stream_handler.setFormatter(formatter)
proxy_logger.addHandler(stream_handler)


class SmartProxy:
    """Smart Proxy."""

    def __init__(
        self,
        username: str,
        password: str,
        url: str,
        port: int,
        proxy_type: str = "http",
        is_active: bool = False,
        logger: logging.Logger = proxy_logger,
    ):
        global _ALL_PROXIES
        self.username = username
        self.password = password
        self.url = url
        self.port = port
        self.proxy_type = proxy_type
        self.is_active = is_active
        self.logger = logger
        self.last_public_ip = None
        # Add to all proxies
        if is_active:
            _ALL_PROXIES.append(self)

    def get_url(self) -> str:
        return f"https://{self.username}:{self.password}@{self.url}:{self.port}"

    def get_dict(self, use_proxy: bool = True) -> dict:
        """Get the proxy dict."""
        if not use_proxy or not self.is_active:
            return {}
        if not self.username or not self.password:
            return {}
        proxy = self.get_url()
        return {
            "http": proxy,
            "https": proxy,
        }

    def get_public_ip(self):
        proxies = self.get_dict()
        if not proxies:
            return None
        try:
            resp = requests.get(
                "https://jsonip.com",
                proxies=proxies,
                verify=False,
            )
            return resp.json()["ip"]
        except Exception as e:
            self.logger.error(red(f"Failed to get proxy public IP: {e}"))
            return None

    async def keep_alive(self):
        """Use the proxy to keep the connection alive."""
        current_ip = self.get_public_ip()
        if not self.get_dict():
            return
        if self.last_public_ip is None:
            self.logger.info(f"Proxy Public IP: {current_ip}")
        elif self.last_public_ip != current_ip and current_ip is not None:
            self.logger.warning(yellow(f"Proxy Public IP changed from {self.last_public_ip} to {current_ip}."))
        if current_ip is not None:
            self.last_public_ip = current_ip

    @classmethod
    def from_config(
        cls,
        config: dict,
        logger: logging.Logger = proxy_logger,
    ) -> "SmartProxy":
        return SmartProxy(
            username=config.get("username"),
            password=config.get("password"),
            url=config.get("url"),
            port=config.get("port"),
            proxy_type=config.get("type", "http"),
            is_active=config.get("is_active", False),
            logger=logger,
        )

    def __repr__(self):
        return f"Proxy: {self.get_url()}"


async def keep_alive():
    """Use the proxy to keep the connection alive."""
    for proxy in _ALL_PROXIES:
        await proxy.keep_alive()
