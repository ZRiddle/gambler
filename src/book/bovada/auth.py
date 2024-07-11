# This file contains the code for parsing the cookies from the response headers
GOOD_COOKIES = ["sid", "JSESSIONID"]


def parse_cookies(cookie_str: str) -> dict:
    cookie_dict = {}
    for cookie in cookie_str.split("; "):
        key, value = cookie.split("=", 1)
        if key in GOOD_COOKIES or key.startswith("TS"):
            cookie_dict[key] = value
    return cookie_dict
