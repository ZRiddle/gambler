"""Code for custom cloudscraper."""
import datetime as dt

import grequests
import requests
import cloudscraper


class CustomCloudScraper:
    """Custom CloudScraper."""

    def __init__(self, base_headers: dict = None, **kwargs):
        """Init.

        Turn off verify for proxies.
        """
        self.scraper = cloudscraper.create_scraper(
            browser={
                'browser': 'chrome',
                'platform': 'ios',
                'mobile': True
            },
            **kwargs
        )
        self.session = requests.Session()
        self.scraper.headers.update(base_headers or {})

        self.scraper.headers["Actual-time"] = str(
            int(dt.datetime.utcnow().replace(tzinfo=dt.timezone.utc).timestamp() * 1000)
        )
        self.scraper.headers["iso-time"] = dt.datetime.utcnow().isoformat()
        self.scraper.headers["Utc-time"] = f"{dt.datetime.utcnow().strftime('%a, %d %b %Y %H:%M:%S GMT')}"
        self.scraper.headers["Utc-Offset"] = f"{int(abs(0 * 60))}"
        self.scraper.headers["Gmt-Offset"] = f"{0}"

    @property
    def headers(self):
        """Headers."""
        return self.scraper.headers

    def _build_headers(self, extra_headers: dict = None):
        headers = self.scraper.headers.copy()
        if extra_headers:
            headers.update(extra_headers)
        return headers

    def add_cookies(self, cookies: dict):
        """Add cookies to the session."""
        for name, value in cookies.items():
            self.session.cookies.set_cookie(requests.cookies.create_cookie(name=name, value=str(value)))

    def get(self, url: str, extra_headers: dict = None, **kwargs):
        """Get."""
        proxies = kwargs.get("proxies", {})
        del kwargs["proxies"]
        return self.session.get(
            url,
            headers=self._build_headers(extra_headers),
            proxies=proxies,
            verify=proxies == {},
            **kwargs,
        )

    def post(self, url: str, extra_headers: dict = None, **kwargs):
        """Post."""
        proxies = kwargs.get("proxies", {})
        del kwargs["proxies"]
        return self.session.post(
            url,
            headers=self._build_headers(extra_headers),
            proxies=proxies,
            verify=proxies == {},
            **kwargs,
        )

    def request(self, method: str, url: str, extra_headers: dict = None, **kwargs):
        """Request."""
        proxies = kwargs.get("proxies", {})
        del kwargs["proxies"]
        return self.session.request(
            method,
            url,
            headers=self._build_headers(extra_headers),
            proxies=proxies,
            verify=proxies == {},
            **kwargs,
        )

    def send(self, request):
        """Send."""
        return self.session.send(request)

    def send_request(self, request):
        """Send request."""
        return self.session.send(request)

    def map(self, requests_list):
        """Map."""
        return grequests.map(requests_list)

    def close(self):
        """Close."""
        self.session.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

